#!/usr/bin/env python3
"""MILO-2 synthetic data generator.

ALL OUTPUT IS SYNTHETIC. Nothing here is Nestlé data. Every level, price,
outlet count and seasonal shape is an assumption set in config/gendata.toml.

Usage:  python3 scripts/gendata.py
Needs:  Python 3.12+ standard library only.

Writes  data/raw/         the data the detection engine may read
        data/answer_key/  planted incidents and expected events (engine must NOT read)

Model for one row (day x region x channel x SKU, plus distributor for TT):
    buying_outlets = Binomial(active_outlets_28d, order probability)
    units          = buying_outlets x units per buying outlet
    net_value_vnd  = units x net price
so  sales = outlets buying x rate of sale x price  holds exactly on every row.

Strategy: clean series -> planted incidents -> snapshot of the truth (t_) -> data glitches ->
sell-in from the truth -> answer key -> self-check. File-level data problems (Q1-Q5) are applied
last, on copies of the rows at write time, so the truth and the series never see them.
"""

import csv
import json
import math
import random
import tomllib
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CFG = ROOT / "config"
OUT = ROOT / "data" / "raw"
KEY = ROOT / "data" / "answer_key"

DRIVER_TYPES = {
    "stockout",
    "delisting",
    "competitor_promo",
    "pricing_error",
    "price_increase",
    "activation",
    "slow_fade",
    "disruption",
}
QUALITY_TYPES = {
    "missing_load",
    "unknown_sku",
    "unit_mismatch",
    "territory_overlap",
    "weekly_feed",
}


class Series:
    """One region x channel x SKU x distributor series (distributor empty outside TT)."""

    __slots__ = (
        "active",
        "buying",
        "units",
        "value",
        "price",
        "listp",
        "pid",
        "c_value",
        "c_units",
        "t_value",
        "t_units",
    )


def md(d):
    return d.strftime("%m-%d")


def month_end(y, m):
    return date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return len(rows)


def main():
    cfg = tomllib.loads((CFG / "gendata.toml").read_text(encoding="utf-8"))
    incidents = cfg["incident"]

    seed = cfg["run"]["seed"]
    start, end = cfg["run"]["start_date"], cfg["run"]["end_date"]
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    N = len(days)
    didx = {d: i for i, d in enumerate(days)}
    regions = cfg["regions"]
    region_ids = [r["id"] for r in regions]
    channels = {c["id"]: c for c in cfg["channels"]}
    channel_ids = list(channels)
    products = cfg["products"]
    prod = {p["id"]: p for p in products}
    cal, sea, defs = cfg["calendar"], cfg["seasonality"], cfg["definitions"]

    # distributors: all but the last get their rounded share, the last takes the remainder
    npp_ids, npp_universe = defaultdict(list), {}
    for r in regions:
        dds = [d for d in cfg["distributors"] if d["region"] == r["id"]]
        assert abs(sum(d["share"] for d in dds) - 1) < 1e-9, r["id"]
        left = r["universe"]["TT"]
        for dd in dds[:-1]:
            npp_universe[dd["id"]] = round(r["universe"]["TT"] * dd["share"])
            left -= npp_universe[dd["id"]]
        npp_universe[dds[-1]["id"]] = left
        npp_ids[r["id"]] = [d["id"] for d in dds]

    def npps_of(r, ch):
        return npp_ids[r] if ch == "TT" else [""]

    for inc in incidents:  # a window outside the data would silently do nothing or raise IndexError
        if inc["type"] != "panel":
            tail = inc["start"] + timedelta(days=1) if inc["type"] == "late_load" else inc["end"]
            if inc["start"] not in didx or tail not in didx:
                raise ValueError(f"incident {inc['id']} is outside the data range")

    def rng(name):
        return random.Random(f"{seed}:{name}")

    # ------------------------------------------------------------ calendar
    tets = cal["tet_dates"]
    tet_d = [min(((d - t).days for t in tets), key=abs) for d in days]

    def in_term(d):
        return md(d) >= cal["school_start"] or md(d) <= cal["school_end"]

    def in_summer(d):
        return cal["summer_start"] <= md(d) < cal["back_to_school_start"]

    def in_bts(d):
        return cal["back_to_school_start"] <= md(d) <= cal["back_to_school_end"]

    def school_mult(d, seg, ch):
        if in_summer(d):
            return sea["summer_factor_ooh"] if ch == "OOH" else sea["summer_factor"][seg]
        if in_bts(d):
            if ch == "OOH":
                return sea["summer_factor_ooh"] if md(d) < cal["school_start"] else 1.10
            return sea["back_to_school_factor"][seg]
        return 1.0

    def tet_buy(dd, closed):
        if dd in (-2, -1):
            return 1 - (1 - closed) * 0.4
        if 0 <= dd <= 3:
            return closed
        if 4 <= dd <= 10:
            return closed + (1 - closed) * (dd - 3) / 8
        return 1.0

    def tet_drop(dd, seg):
        g = sea["tet_gift_boost"][seg]
        if -28 <= dd <= -15:
            return 1 + g * 0.4 * (dd + 28) / 13
        if -14 <= dd <= -3:
            return 1 + g * (0.4 + 0.6 * (dd + 14) / 11)
        if dd in (-2, -1):
            return 1 + g * 0.5
        if 0 <= dd <= 10:
            return 0.9
        return 1.0

    # ------------------------------------------------------------ list prices
    def list_price_path(p):
        out, react = [], []
        for d in days:
            lp, rc = p["list_price"], 1.0
            for ch in cfg["price_changes"]:
                if ch["date"] <= d and ch["scope"] in ("all", p["segment"]):
                    lp *= 1 + ch["pct"]
                    rc *= 1 - sea["price_change_volume_reaction"] * ch["pct"]
            out.append(round(lp / 10) * 10)
            react.append(rc)
        return out, react

    # ------------------------------------------------------------ promotions (known events)
    rp = rng("promos")
    promos = []
    for ch in ("TT", "MT", "eCommerce"):
        for seg in ("RTD", "Powder"):
            seg_skus = [p["id"] for p in products if p["segment"] == seg and ch in p["channels"]]
            t = rp.randint(10, 45)
            while t < N:
                length = rp.choice([7, 10, 14])
                if any(-3 <= tet_d[j] <= 10 for j in range(t, min(N, t + length))):
                    t += 14
                    continue
                depth = round(rp.uniform(0.08, 0.20), 2)
                if ch != "TT" or rp.random() < 0.6:
                    regs = list(region_ids)
                else:
                    regs = sorted(rp.sample(region_ids, rp.randint(2, 3)), key=region_ids.index)
                skus = list(seg_skus) if rp.random() < 0.7 else [rp.choice(seg_skus)]
                promos.append(
                    dict(
                        start=days[t],
                        end=days[t] + timedelta(days=length - 1),
                        channel=ch,
                        regions=regs,
                        skus=skus,
                        depth=depth,
                        mechanic=rp.choice(["price_off", "buy_x_get_y"]),
                    )
                )
                t += length + rp.randint(35, 70)
    for d in days:
        if md(d) in cal["ecom_double_days"]:
            promos.append(
                dict(
                    start=d,
                    end=d,
                    channel="eCommerce",
                    regions=list(region_ids),
                    skus=[p["id"] for p in products if "eCommerce" in p["channels"]],
                    depth=0.20,
                    mechanic="double_day",
                )
            )
    promos.sort(key=lambda x: (x["start"], x["channel"], x["skus"][0]))
    rf = rng("funded_by")  # own stream so it cannot shift the promotion calendar
    for n, pr in enumerate(promos, 1):
        pr["id"] = f"P{n:03d}"
        pr["funded_by"] = "chain_joint" if pr["channel"] == "MT" and rf.random() < 0.5 else "nestle"

    # done after ids and funding are drawn, so no random stream moves; a promotion near a
    # quarter-end load would hide the pipeline signal the load is meant to show
    for inc in incidents:
        if inc["type"] != "sell_in_load":
            continue
        lo, hi = inc["start"] - timedelta(days=7), inc["end"] + timedelta(days=7)
        for pr in promos:
            if (
                pr["channel"] == "TT"
                and pr["start"] <= hi
                and pr["end"] >= lo
                and set(pr["skus"]) & set(inc["skus"])
            ):
                pr["regions"] = [r for r in pr["regions"] if r not in inc["regions"]]
    promos = [pr for pr in promos if pr["regions"]]

    p_depth = defaultdict(lambda: [0.0] * N)
    p_post = defaultdict(lambda: [0.0] * N)
    p_id = defaultdict(lambda: [""] * N)
    p_dd = defaultdict(lambda: [False] * N)
    for pr in promos:
        s = didx[pr["start"]]
        e = min(N - 1, s + (pr["end"] - pr["start"]).days)
        for r in pr["regions"]:
            for sku in pr["skus"]:
                k = (r, pr["channel"], sku)
                for i in range(s, e + 1):
                    if pr["depth"] > p_depth[k][i]:
                        p_depth[k][i] = pr["depth"]
                        p_id[k][i] = pr["id"]
                    p_dd[k][i] = p_dd[k][i] or pr["mechanic"] == "double_day"
                if pr["mechanic"] != "double_day":
                    for i in range(e + 1, min(N, e + 6)):
                        p_post[k][i] = max(p_post[k][i], pr["depth"])

    # ------------------------------------------------------------ clean daily series
    series = {}
    ra = rng("affinity")
    for r in regions:
        for ch_id, ch in channels.items():
            rc = rng(f"common:{r['id']}:{ch_id}")
            common = [rc.gauss(0, ch["noise_common"]) for _ in range(N)]
            for p in products:
                if ch_id not in p["channels"]:
                    continue
                handling0, drop0 = p["channels"][ch_id]
                aff_h, aff_d = ra.uniform(0.88, 1.12), ra.uniform(0.85, 1.15)
                listp, react = list_price_path(p)
                for npp in npps_of(r["id"], ch_id):
                    key = (r["id"], ch_id, p["id"], npp)
                    k3 = key[:3]  # promotions are set per region x channel x SKU
                    rr = rng("row:" + ":".join(k for k in key if k))
                    S = Series()
                    S.active, S.buying, S.units, S.value, S.price = [], [], [], [], []
                    S.listp, S.pid = listp, p_id[k3]
                    universe = npp_universe[npp] if npp else r["universe"][ch_id]
                    x = 0.0
                    for i, d in enumerate(days):
                        yrs = i / 365.25
                        wd = d.weekday()
                        x = 0.99 * x + rr.gauss(0, 0.004)
                        handling = min(
                            0.98,
                            handling0
                            * aff_h
                            * math.exp(x)
                            * (1 + sea["handling_growth_per_year"]) ** yrs,
                        )
                        active = max(1, round(universe * handling))
                        depth = p_depth[k3][i]
                        in_promo = depth > 0
                        prob = (
                            ch["order_prob"]
                            * ch["weekday_buy"][wd]
                            * tet_buy(tet_d[i], ch["tet_closed"])
                            * (1 + sea["promo_buy_lift"] * depth)
                            * math.exp(rr.gauss(0, ch["noise_buy"]))
                        )
                        buying = rr.binomialvariate(active, min(0.98, max(0.0, prob)))
                        drop = (
                            drop0
                            * aff_d
                            * (1 + r["growth"]) ** yrs
                            * ch["weekday_drop"][wd]
                            * tet_drop(tet_d[i], p["segment"])
                            * school_mult(d, p["segment"], ch_id)
                            * react[i]
                            * math.exp(common[i] + rr.gauss(0, ch["noise_drop"]))
                        )
                        if in_promo:
                            drop *= (1 - depth) ** (-ch["promo_elasticity"])
                            if p_dd[k3][i]:
                                drop *= sea["double_day_extra"]
                        elif p_post[k3][i] > 0:
                            drop *= 1 - sea["post_promo_dip"] * p_post[k3][i]
                        price = (
                            listp[i]
                            * ch["price_index"]
                            * (1 - depth)
                            * math.exp(rr.gauss(0, 0.004))
                        )
                        units = round(buying * drop)
                        S.active.append(active)
                        S.buying.append(buying)
                        S.units.append(units)
                        S.price.append(price)
                        S.value.append(round(units * price))
                    S.c_value, S.c_units = S.value[:], S.units[:]
                    series[key] = S

    # ------------------------------------------------------------ incidents
    def scope(inc):
        regs = region_ids if inc.get("regions", ["*"]) == ["*"] else inc["regions"]
        chs = channel_ids if inc.get("channels", ["*"]) == ["*"] else inc["channels"]
        if "segment" in inc:
            skus = [p["id"] for p in products if p["segment"] == inc["segment"]]
        elif inc.get("skus", ["*"]) == ["*"]:
            skus = list(prod)
        else:
            skus = inc["skus"]
        return [
            k
            for k in series
            if k[0] in regs and k[1] in chs and k[2] in skus and inc.get("npp", k[3]) == k[3]
        ]

    def profile(m, i, s, e, shape, rec):
        if i < s or m == 1:
            return 1.0
        if i <= e:
            return 1 + (m - 1) * (i - s + 1) / (e - s + 1) if shape == "ramp" else m
        if rec and i <= e + rec:
            return m + (1 - m) * (i - e) / (rec + 1)
        return 1.0

    effect = defaultdict(int)  # incident id -> VND effect (actual minus what would have happened)
    comp_gain = defaultdict(float)  # (year, month, region, channel, segment, competitor) -> VND
    W = defs["active_window_days"]

    for inc in incidents:
        if inc["type"] not in DRIVER_TYPES:
            continue
        s, e = didx[inc["start"]], min(N - 1, didx.get(inc["end"], N - 1))
        mb, mdr, mp = inc.get("m_buy", 1), inc.get("m_drop", 1), inc.get("m_price", 1)
        shape, rec = inc.get("shape", "step"), inc.get("recovery_days", 0)
        last = min(N - 1, e + rec + W)
        pb = {i: profile(mb, i, s, e, shape, rec) for i in range(s - W, last + 1)}
        hit = scope(inc)
        assert hit, f"incident {inc['id']} matches no series"
        for key in hit:
            S = series[key]
            seg = prod[key[2]]["segment"]
            for i in range(s, last + 1):
                b_m, d_m, p_m = (
                    pb[i],
                    profile(mdr, i, s, e, shape, rec),
                    profile(mp, i, s, e, shape, rec),
                )
                # active outlets follow buying outlets with the trailing-window lag
                a_m = 1 + 0.9 * sum(pb[j] - 1 for j in range(i - W + 1, i + 1)) / W
                S.active[i] = max(
                    S.buying[i], 1, round(S.active[i] * a_m)
                )  # a buying outlet is active
                if b_m == d_m == p_m == 1:
                    continue
                before = S.value[i]
                b0, u0 = S.buying[i], S.units[i]
                drop = u0 / b0 if b0 else 0.0
                b1 = min(S.active[i], round(b0 * b_m))
                u1 = round(b1 * drop * d_m)
                S.price[i] *= p_m
                S.buying[i], S.units[i], S.value[i] = b1, u1, round(u1 * S.price[i])
                effect[inc["id"]] += S.value[i] - before
                if inc["type"] == "competitor_promo":
                    d = days[i]
                    comp_gain[(d.year, d.month, key[0], key[1], seg, inc["competitor"])] += (
                        before - S.value[i]
                    ) * cfg["share"]["promo_transfer"]

    for S in series.values():  # "true" sales: business incidents in, data glitches out
        S.t_value, S.t_units = S.value[:], S.units[:]

    for inc in incidents:
        if inc["type"] in ("late_load", "duplicate_load"):
            assert scope(inc), f"incident {inc['id']} matches no series"
        if inc["type"] == "late_load":
            i = didx[inc["start"]]
            for key in scope(inc):
                S = series[key]
                S.buying[i + 1] += S.buying[i]
                S.units[i + 1] += S.units[i]
                S.value[i + 1] += S.value[i]
                S.buying[i] = S.units[i] = S.value[i] = 0

    # ----------------------------------------------------------- sell-in and distributor stock (TT)
    blocked, hand_to_mouth, loads = defaultdict(set), defaultdict(set), defaultdict(dict)
    for inc in incidents:
        if inc.get("supply_block"):
            s, e = didx[inc["start"]], min(N - 1, didx.get(inc["end"], N - 1))
            for _r, _c, sku, npp in scope(inc):
                blocked[(npp, sku)].update(range(s - defs["stock_target_days"], s))
                hand_to_mouth[(npp, sku)].update(range(s, e + 1))
        if inc["type"] == "sell_in_load":
            s, e = didx[inc["start"]], didx[inc["end"]]
            for _r, _c, sku, npp in scope(inc):
                for i in range(s, e + 1):
                    loads[(npp, sku)][i] = (inc["extra_cover_days"] / (e - s + 1), inc["id"])

    sellin_rows = []
    for (r, c, sku, npp), S in series.items():
        if c != "TT":
            continue
        rs, case = (npp, sku), prod[sku]["units_per_case"]
        sec = S.t_units
        avg = sum(sec[:14]) / 14
        stock = round(defs["stock_target_days"] * avg)
        for i, d in enumerate(days):
            if i >= 14:
                avg = sum(sec[i - 14 : i]) / 14
            target = (
                defs["stock_target_days_pre_tet"]
                if -21 <= tet_d[i] <= -3
                else defs["stock_target_days"]
            )
            order = 0
            if i in hand_to_mouth[rs] or (i in blocked[rs] and stock < sec[i]):
                order = max(0, sec[i] - stock)  # emergency top-ups only
            elif i in blocked[rs]:
                order = 0
            elif d.weekday() in (0, 3) and not 0 <= tet_d[i] <= 4:
                order = max(0, round((target * avg - stock) / case) * case)
            if i in loads[rs]:
                extra_days, iid = loads[rs][i]
                extra = round(extra_days * avg / case) * case
                order += extra
                effect[iid] += round(extra * S.listp[i] * (1 - defs["distributor_margin"]))
            stock = max(0, stock + order - sec[i])
            sellin_rows.append(
                [
                    d.isoformat(),
                    r,
                    sku,
                    order,
                    round(order * S.listp[i] * (1 - defs["distributor_margin"])),
                    stock,
                    round(stock / avg, 1) if avg else "",
                    npp,
                ]
            )

    # ----------------------------------------------------------- monthly share (retail audit style)
    sh = cfg["share"]
    months = []
    y, m = start.year, start.month
    while month_end(y, m) + timedelta(days=sh.get("lag", defs["share_publish_lag_days"])) <= end:
        months.append((y, m))
        y, m = y + (m == 12), m % 12 + 1
    agg = defaultdict(
        lambda: [0.0, 0.0, 0.0, 0.0]
    )  # true value, clean value, true volume, clean volume
    for (r, c, sku, _npp), S in series.items():
        if c not in sh["audit_channels"]:
            continue
        p = prod[sku]
        for i, d in enumerate(days):
            a = agg[(d.year, d.month, r, c, p["segment"])]
            a[0] += S.t_value[i]
            a[1] += S.c_value[i]
            a[2] += S.t_units[i] * p["unit_volume"]
            a[3] += S.c_units[i] * p["unit_volume"]
    rsh = rng("share")
    reg_off = {(r, seg): rsh.uniform(-0.05, 0.05) for r in region_ids for seg in ("RTD", "Powder")}
    share_rows = []
    for n, (y, m) in enumerate(months):
        period = f"{y}-{m:02d}"
        pub = (month_end(y, m) + timedelta(days=defs["share_publish_lag_days"])).isoformat()
        for r in region_ids:
            for c in sh["audit_channels"]:
                for seg in ("RTD", "Powder"):
                    tv, cv, tvol, cvol = agg[(y, m, r, c, seg)]
                    base = (
                        sh["base_share_narrow"][seg]
                        + reg_off[(r, seg)]
                        + (0.02 if c == "MT" else 0)
                        + 0.01 * math.sin(n / 5)
                        + rsh.gauss(0, sh["noise"])
                    )
                    others = cv * (1 / base - 1)
                    brand_val = {"Milo": tv}
                    for b, w in sh["competitors"].items():
                        brand_val[b] = others * w * math.exp(rsh.gauss(0, 0.02)) + comp_gain.get(
                            (y, m, r, c, seg, b), 0
                        )
                    milo_ppv = cv / cvol
                    brand_vol = {"Milo": tvol}
                    for b in sh["competitors"]:
                        brand_vol[b] = brand_val[b] / (milo_ppv * sh["competitor_price_index"][b])
                    tot_v, tot_q = sum(brand_val.values()), sum(brand_vol.values())
                    for b in brand_val:
                        share_rows.append(
                            [
                                period,
                                pub,
                                r,
                                c,
                                seg,
                                "narrow",
                                b,
                                round(100 * brand_val[b] / tot_v, 2),
                                round(100 * brand_vol[b] / tot_q, 2),
                                round(tot_v),
                            ]
                        )
                    wide_v = tot_v / (sh["wide_factor"][seg] * math.exp(rsh.gauss(0, 0.01)))
                    wide_q = tot_q / (sh["wide_factor"][seg] * 0.9)
                    for b, v, q in (("Milo", tv, tvol), ("All others", wide_v - tv, wide_q - tvol)):
                        share_rows.append(
                            [
                                period,
                                pub,
                                r,
                                c,
                                seg,
                                "wide",
                                b,
                                round(100 * v / wide_v, 2),
                                round(100 * q / wide_q, 2),
                                round(wide_v),
                            ]
                        )

    # -------------------------------------------------- monthly penetration (household panel style)
    pen = cfg["penetration"]
    panel_inc = [x for x in incidents if x["type"] == "panel"]
    rpen = rng("penetration")
    pen_rows = []
    y, m = start.year, start.month + 2  # first complete 12-week window
    while month_end(y, m) + timedelta(days=defs["penetration_publish_lag_days"]) <= end:
        pe = month_end(y, m)
        yrs = (pe - start).days / 365.25
        for srs in pen["series"]:
            seg = srs["segment"]
            seasonal = 0.0
            if m in (1, 2, 3) and seg != "RTD":
                seasonal += 1.2
            if m in (7, 8) and seg != "Powder":
                seasonal -= 0.8
            p_pct = srs["base"] + 0.3 * yrs + seasonal + rpen.gauss(0, pen["noise_points"])
            for inc in panel_inc:
                if (
                    inc["area"] == srs["area"]
                    and seg in inc["segments"]
                    and inc["start"] <= pe <= inc["end"]
                ):
                    k = (pe.year - inc["start"].year) * 12 + pe.month - inc["start"].month
                    p_pct += inc["segments"][seg][k]
            freq = srs["frequency"] * math.exp(rpen.gauss(0, 0.012))
            trip = srs["spend_per_trip"] * (1.03**yrs) * math.exp(rpen.gauss(0, 0.01))
            pen_rows.append(
                [
                    f"12 w/e {pe.isoformat()}",
                    pe.isoformat(),
                    (pe + timedelta(days=defs["penetration_publish_lag_days"])).isoformat(),
                    srs["area"],
                    seg,
                    round(p_pct, 1),
                    round(freq, 2),
                    round(trip, -2),
                    round(freq * trip, -2),
                ]
            )
        y, m = y + (m == 12), m % 12 + 1

    # ------------------------------------------------------------ write data
    counts = {}
    sales_rows = [
        [
            d.isoformat(),
            key[0],
            key[1],
            key[2],
            S.active[i],
            S.buying[i],
            S.units[i],
            S.value[i],
            S.listp[i],
            S.pid[i],
            key[3],
        ]
        for i, d in enumerate(days)
        for key, S in series.items()
    ]
    # checked on the truth: the Q passes below break these rules on purpose
    neg = sum(1 for row in sales_rows if min(row[4:9]) < 0)

    # file-level data problems, applied to the row copies only
    def window_of(inc):
        return inc["start"].isoformat(), inc["end"].isoformat()

    for inc in incidents:
        t, npp = inc["type"], inc.get("npp")
        if t not in QUALITY_TYPES:
            continue
        lo, hi = window_of(inc)
        mine = [r for r in sales_rows if r[10] == npp and lo <= r[0] <= hi]
        assert mine, f"incident {inc['id']} matches no rows"
        if t == "missing_load":
            sales_rows = [r for r in sales_rows if not (r[10] == npp and lo <= r[0] <= hi)]
            sellin_rows = [r for r in sellin_rows if not (r[7] == npp and lo <= r[0] <= hi)]
        elif t == "unknown_sku":
            for r in mine:
                if r[3] in inc["skus"]:
                    r[3] = inc["sku_to"]
        elif t == "unit_mismatch":
            for r in mine:
                r[6] = round(r[6] / prod[r[3]]["units_per_case"])
        elif t == "territory_overlap":
            first = npp_ids[inc["regions"][0]][0]
            other = {(r[0], r[3]): r[4] for r in sales_rows if r[10] == first}
            universe = sum(npp_universe[n] for n in npp_ids[inc["regions"][0]])
            for r in mine:  # both NPPs together end up at universe x (1 + overlap_pct)
                r[4] += max(
                    0, round(universe * (1 + inc["overlap_pct"])) - other[(r[0], r[3])] - r[4]
                )
        elif t == "weekly_feed":
            wk = defaultdict(lambda: [0, 0, 0])  # units, value, max buying
            for r in mine:
                dt = date.fromisoformat(r[0])
                a = wk[(r[3], dt - timedelta(days=dt.weekday()))]
                a[0], a[1], a[2] = a[0] + r[6], a[1] + r[7], max(a[2], r[5])
            for r in mine:
                dt = date.fromisoformat(r[0])
                if dt.weekday() == 6:
                    r[6], r[7], r[5] = wk[(r[3], dt - timedelta(days=6))]
            sales_rows = [
                r
                for r in sales_rows
                if not (r[10] == npp and lo <= r[0] <= hi)
                or date.fromisoformat(r[0]).weekday() == 6
            ]

    for inc in (
        incidents
    ):  # duplicate load: the same rows twice, so the key repeats; the truth stays single
        if inc["type"] == "duplicate_load":
            keys, day = set(scope(inc)), inc["start"].isoformat()
            twice = [r for r in sales_rows if r[0] == day and (*r[1:4], r[10]) in keys]
            assert twice, f"incident {inc['id']} matches no rows"
            effect[inc["id"]] += sum(r[7] for r in twice)
            ids = {id(r) for r in twice}
            sales_rows = [x for r in sales_rows for x in ((r, r) if id(r) in ids else (r,))]

    counts["sales_daily.csv"] = write_csv(
        OUT / "sales_daily.csv",
        [
            "date",
            "region",
            "channel",
            "sku",
            "active_outlets_28d",
            "buying_outlets",
            "units",
            "net_value_vnd",
            "list_price_vnd",
            "promo_id",
            "npp_id",
        ],
        sales_rows,
    )
    sellin_rows.sort(key=lambda x: (x[0], region_ids.index(x[1])))
    counts["sellin_daily.csv"] = write_csv(
        OUT / "sellin_daily.csv",
        [
            "date",
            "region",
            "sku",
            "sell_in_units",
            "sell_in_value_vnd",
            "distributor_stock_units",
            "days_of_cover",
            "npp_id",
        ],
        sellin_rows,
    )
    counts["share_monthly.csv"] = write_csv(
        OUT / "share_monthly.csv",
        [
            "period",
            "published_date",
            "region",
            "channel",
            "segment",
            "category_basis",
            "brand",
            "value_share_pct",
            "volume_share_pct",
            "category_value_vnd",
        ],
        share_rows,
    )
    counts["penetration_monthly.csv"] = write_csv(
        OUT / "penetration_monthly.csv",
        [
            "period",
            "period_end",
            "published_date",
            "area",
            "segment",
            "penetration_pct",
            "frequency",
            "spend_per_trip_vnd",
            "spend_per_buyer_vnd",
        ],
        pen_rows,
    )
    counts["dim_date.csv"] = write_csv(
        OUT / "dim_date.csv",
        [
            "date",
            "weekday",
            "iso_week",
            "tet_day_index",
            "tet_window",
            "school_term",
            "summer_holiday",
            "back_to_school",
            "ecom_double_day",
        ],
        [
            [
                d.isoformat(),
                d.strftime("%a"),
                d.isocalendar()[1],
                tet_d[i],
                int(-28 <= tet_d[i] <= 10),
                int(in_term(d)),
                int(in_summer(d)),
                int(in_bts(d)),
                int(md(d) in cal["ecom_double_days"]),
            ]
            for i, d in enumerate(days)
        ],
    )
    counts["dim_product.csv"] = write_csv(
        OUT / "dim_product.csv",
        [
            "sku",
            "name",
            "segment",
            "pack",
            "unit_volume",
            "volume_unit",
            "channels",
            "units_per_case",
        ],
        [
            [
                p["id"],
                p["name"],
                p["segment"],
                p["pack"],
                p["unit_volume"],
                p["volume_unit"],
                "|".join(p["channels"]),
                p["units_per_case"],
            ]
            for p in products
        ],
    )
    counts["dim_region_channel.csv"] = write_csv(
        OUT / "dim_region_channel.csv",
        ["region", "region_name", "channel", "universe_outlets"],
        [[r["id"], r["name"], c, r["universe"][c]] for r in regions for c in channel_ids],
    )
    counts["dim_distributor.csv"] = write_csv(
        OUT / "dim_distributor.csv",
        ["npp_id", "region", "share", "universe_outlets"],
        [[d["id"], d["region"], d["share"], npp_universe[d["id"]]] for d in cfg["distributors"]],
    )
    counts["promotions.csv"] = write_csv(
        OUT / "promotions.csv",
        [
            "promo_id",
            "start_date",
            "end_date",
            "channel",
            "regions",
            "skus",
            "mechanic",
            "depth_pct",
            "funded_by",
        ],
        [
            [
                pr["id"],
                pr["start"].isoformat(),
                pr["end"].isoformat(),
                pr["channel"],
                "|".join(pr["regions"]),
                "|".join(pr["skus"]),
                pr["mechanic"],
                round(pr["depth"] * 100),
                pr["funded_by"],
            ]
            for pr in promos
        ],
    )
    counts["price_changes.csv"] = write_csv(
        OUT / "price_changes.csv",
        ["effective_date", "scope", "change_pct"],
        [
            [c["date"].isoformat(), c["scope"], round(c["pct"] * 100, 1)]
            for c in cfg["price_changes"]
        ],
    )

    # ------------------------------------------------------------ write answer key
    def planted(inc):
        parts = [
            f"{k}={inc[k]}"
            for k in (
                "m_buy",
                "m_drop",
                "m_price",
                "shape",
                "extra_cover_days",
                "segments",
                "competitor",
                "sku_to",
                "overlap_pct",
            )
            if k in inc
        ]
        return "; ".join(parts)

    key_rows = []
    for inc in incidents:
        table = inc.get("table") or {
            "sell_in_load": "sellin_daily",
            "panel": "penetration_monthly",
        }.get(inc["type"], "sales_daily")
        skus = (
            [f"segment:{inc['segment']}"]
            if "segment" in inc
            else list(inc.get("segments", inc.get("skus", ["*"])))
        )
        eff = effect.get(inc["id"], 0)
        key_rows.append(
            [
                inc["id"],
                inc["type"],
                inc["title"],
                inc["start"].isoformat(),
                inc["end"].isoformat(),
                int(inc["end"] >= end),
                "|".join(inc.get("regions", [inc.get("area", "*")])),
                "|".join(inc.get("channels", ["*"])),
                "|".join(skus),
                inc["true_driver"],
                "up" if eff > 0 else "down" if eff < 0 else "none",
                planted(inc),
                eff if inc["type"] not in {"late_load", "panel"} | QUALITY_TYPES else "",
                table,
                inc["explanation"],
                inc.get("npp", ""),
            ]
        )
    write_csv(
        KEY / "incidents.csv",
        [
            "incident_id",
            "type",
            "title",
            "start_date",
            "end_date",
            "open_at_data_end",
            "regions",
            "channels",
            "skus",
            "true_driver",
            "direction",
            "planted_effect",
            "value_effect_vnd",
            "table",
            "explanation",
            "npp_id",
        ],
        key_rows,
    )

    expected = []
    for t in tets:
        if start <= t <= end:
            expected.append(
                [
                    "tet",
                    (t - timedelta(days=28)).isoformat(),
                    (t + timedelta(days=10)).isoformat(),
                    "all",
                    "Build-up before Tet, near-zero sales during, recovery after",
                ]
            )
    for yy in range(start.year, end.year + 1):
        expected.append(
            [
                "summer_holiday",
                f"{yy}-{cal['summer_start']}",
                f"{yy}-08-19",
                "RTD, strongest in OOH",
                "Lower ready-to-drink sales while schools are closed",
            ]
        )
        expected.append(
            [
                "back_to_school",
                f"{yy}-{cal['back_to_school_start']}",
                f"{yy}-{cal['back_to_school_end']}",
                "RTD mainly",
                "Seasonal uplift",
            ]
        )
    for c in cfg["price_changes"]:
        expected.append(
            [
                "list_price_change",
                c["date"].isoformat(),
                "",
                c["scope"],
                f"Planned +{c['pct'] * 100:.0f}% list price; small permanent volume reaction",
            ]
        )
    for d in days:
        if md(d) in cal["ecom_double_days"]:
            expected.append(
                [
                    "ecom_double_day",
                    d.isoformat(),
                    d.isoformat(),
                    "eCommerce",
                    "Sales spike with a recorded promotion",
                ]
            )
    expected.append(
        [
            "promotions",
            "",
            "",
            "see data/raw/promotions.csv",
            f"{len(promos)} recorded promotions: uplift during, dip for 5 days after",
        ]
    )
    write_csv(
        KEY / "expected_events.csv", ["event", "start_date", "end_date", "scope", "note"], expected
    )

    notice = (
        f"{cfg['run']['label']}\n\nEvery file in this folder was produced by scripts/gendata.py "
        "from invented settings.\nIt contains no Nestlé data and no real market figures. "
        "Do not present any number here as real.\n"
    )
    (OUT / "_SYNTHETIC_DATA_NOTICE.txt").write_text(notice, encoding="utf-8")
    (KEY / "_SYNTHETIC_DATA_NOTICE.txt").write_text(
        notice + "\nThis folder is the answer key. The detection engine must not read it.\n",
        encoding="utf-8",
    )
    (OUT / "manifest.json").write_text(
        json.dumps(
            {
                "synthetic": True,
                "label": cfg["run"]["label"],
                "seed": seed,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "sales_definition": defs["sales_definition"],
                "rows": counts,
                "planted_incidents": len(incidents),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # ------------------------------------------------------------ self-checks and summary
    bad = sum(
        1
        for S in series.values()
        for i in range(N)
        if (S.buying[i] == 0) != (S.units[i] == 0) and S.units[i] > 0
    )
    over = sum(1 for S in series.values() for i in range(N) if S.buying[i] > S.active[i])
    print(cfg["run"]["label"])
    print(f"{start} to {end}: {N} days, {len(series)} series")
    for name, n in counts.items():
        print(f"  {name:28s}{n:>9,} rows")
    print(
        f"checks: units without buying outlets={bad}, buying>active={over}, negative values={neg}"
    )
    for yy in range(start.year, end.year + 1):
        tot = sum(S.value[i] for S in series.values() for i, d in enumerate(days) if d.year == yy)
        print(f"  total net value {yy}: {tot / 1e9:,.0f} bn VND (synthetic)")
    print("planted incidents (VND effect vs. what would have happened):")
    for row in key_rows:
        v = f"{row[12] / 1e9:+8.2f} bn" if row[12] != "" else "     n/a   "
        print(f"  {row[0]}  {row[3]}..{row[4]}  {v}  {row[2]}")
    assert bad == 0 and over == 0 and neg == 0, "self-check failed"


if __name__ == "__main__":
    main()
