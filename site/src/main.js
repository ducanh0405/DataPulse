// The explainer site. Every number comes from data.json, written by
// scripts/dump_site_data.py from the project's own code; every sentence from text.js.
import "./style.css";
import DATA from "./data.json";
import { TEXT } from "./text.js";

const LANGS = ["vi", "en"];
let lang = LANGS.includes(document.documentElement.lang) ? document.documentElement.lang : "en";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const active = { watch: 0, ask: 0 };
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

// -- words and numbers ----------------------------------------------------------------------

function t(key, vars = {}) {
  const s = TEXT[lang][key] ?? TEXT.en[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? vars[k] : `{${k}}`));
}
const locale = () => (lang === "vi" ? "vi-VN" : "en-US");
const nf = (v, d = 0) =>
  new Intl.NumberFormat(locale(), { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
const bn = (v, d = 2) => (lang === "vi" ? `${nf(v / 1e9, d)} tỷ` : `${nf(v / 1e9, d)} bn`);
const pct = (x, d = 1) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${nf(Math.abs(x) * 100, d)}%`;
const iso = (s) => new Date(`${s}T00:00:00`);
function day(s, withYear = false) {
  const d = iso(s);
  if (lang === "vi") {
    const p = (n) => String(n).padStart(2, "0");
    return `${p(d.getDate())}/${p(d.getMonth() + 1)}${withYear ? `/${d.getFullYear()}` : ""}`;
  }
  return d.toLocaleDateString("en-GB", withYear ? { day: "numeric", month: "short", year: "numeric" } : { day: "numeric", month: "short" });
}
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const label = (l) => (l && typeof l === "object" ? l[lang] ?? l.en : l);

const W = DATA.watch;
const byKey = (k) => W.incidents.findIndex((i) => i.key === k);
const I16 = byKey("I16");
const I17 = byKey("I17");
const ASK = Object.fromEntries(DATA.ask.map((a) => [a.id, a]));
const ex = (id) => ASK[id][lang] ?? ASK[id].vi; // the document example is Vietnamese only

// -- static text ----------------------------------------------------------------------------

function applyText() {
  document.documentElement.lang = lang;
  document.title = t("meta.title");
  $$("[data-t]").forEach((el) => (el.innerHTML = t(el.dataset.t)));
  $$("[data-t-title]").forEach((el) => {
    el.title = t(el.dataset.tTitle);
    el.setAttribute("aria-label", t(el.dataset.tTitle));
  });
  $$(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
}

// -- hero: the Southeast TT stock-out (I17), drawn from its real 12 weeks -------------------

function hero() {
  const inc = W.incidents[I17];
  const pts = inc.trend.map((p) => p[1]);
  const max = Math.max(...pts) * 1.08;
  const w = 1000, h = 130;
  const xy = pts.map((v, i) => [(i / (pts.length - 1)) * (w - 230), 10 + (h - 20) * (1 - v / max)]);
  const d = xy.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");
  const [lx, ly] = xy.at(-1);
  $("#pulse").innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="I17">
    <path d="${d}" fill="none" stroke="var(--brand)" stroke-width="3" stroke-linejoin="round" class="hp"/>
    <circle cx="${lx}" cy="${ly}" r="7" fill="var(--down)"><animate attributeName="r" values="6;11;6" dur="1.6s" repeatCount="indefinite"/></circle>
    <text x="${lx + 16}" y="${ly + 4}" fill="var(--down)" font-family="var(--mono)" font-size="16" font-weight="600">${esc(inc.region)} ${esc(inc.channel)} ${pct(inc.change_pct)}</text>
  </svg>`;
  const p = $("#pulse .hp");
  if (!reduced && p.getTotalLength) {
    const len = p.getTotalLength();
    p.style.strokeDasharray = len;
    p.style.strokeDashoffset = len;
    p.animate([{ strokeDashoffset: len }, { strokeDashoffset: 0 }], { duration: 1800, easing: "ease-out", fill: "forwards" });
  }
}

// -- Watch ----------------------------------------------------------------------------------

function lineChart(inc) {
  const w = 560, h = 230, pl = 44, pr = 10, pt = 24, pb = 26;
  const pts = inc.trend;
  const vals = pts.flatMap((p) => [p[1], p[2]]).filter((v) => v != null);
  const max = Math.max(...vals) * 1.1;
  const x = (i) => pl + (i / (pts.length - 1)) * (w - pl - pr);
  const y = (v) => pt + (1 - v / max) * (h - pt - pb);
  const path = (k) => pts.map((p, i) => (p[k] == null ? "" : `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[k]).toFixed(1)}`)).join("");
  const from = pts.findIndex((p) => p[0] >= inc.start_week);
  const band = pts.slice(from).map((p, j) => [x(from + j), y(p[2])])
    .concat(pts.slice(from).map((p, j) => [x(from + j), y(p[1])]).reverse());
  const ticks = [0, max / 2, max].map((v) => `<line class="axis" x1="${pl}" x2="${w - pr}" y1="${y(v)}" y2="${y(v)}"/><text x="${pl - 6}" y="${y(v) + 4}" text-anchor="end">${nf(v / 1e9, 1)}</text>`).join("") +
    `<text x="${pl}" y="${pt - 6}" text-anchor="start">${lang === "vi" ? "tỷ đồng" : "billion VND"}</text>`;
  const xl = pts.map((p, i) => ((pts.length - 1 - i) % 2 === 0 ? `<text x="${x(i)}" y="${h - 6}" text-anchor="middle">${day(p[0])}</text>` : "")).join("");
  return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(t("watch.chart"))}">
    ${ticks}${xl}
    <polygon class="gapband" points="${band.map((p) => p.join(",")).join(" ")}"/>
    <path class="bas draw" d="${path(2)}"/>
    <path class="act draw" d="${path(1)}"/>
  </svg>`;
}

function watchStage() {
  const inc = W.incidents[I16];
  const L = W[lang];
  const srcs = [
    ["watch.src.sales", true], ["watch.src.sellin", true], ["watch.src.stock", false],
    ["watch.src.share", false], ["watch.src.pen", false], ["watch.src.cal", false],
  ];
  const tiles = srcs.map(([k], i) => `<div class="tile${i < 2 ? " bad" : ""}">${t(k)}
      <span class="st">${i < 2 ? "⚠ NPP-HCMC-01 · " + t("watch.bad") : "✓ " + t("watch.ok")}</span></div>`).join("");
  const last = inc.trend.at(-1)[1];
  const bases = inc.baselines.map((b) => `<div class="base"><span>${t("watch." + b.key)}</span>
      <span class="v">${bn(b.expected)} → ${bn(last)}</span>
      <span class="ag${b.agrees ? "" : " no"}">${b.agrees ? "✓ " + t("watch.agree") : t("watch.disagree")}</span></div>`).join("");
  const nAgree = inc.baselines.filter((b) => b.agrees).length;
  const hcmc = W.incidents[byKey("I18")];
  const hcmcAgree = hcmc.baselines.filter((b) => b.agrees).length;
  const shareRow = (name, v) => `<div class="row"><span>${t(name)}</span>
      <span class="bar"><i class="${v < 0 ? "neg" : ""}" data-w="${Math.min(Math.abs(v) * 100, 100)}"></i></span>
      <span class="v">${pct(v)}</span></div>`;
  const splitCase = (i, clear) => {
    const c = W.incidents[i].cause;
    const inc2 = W.incidents[i];
    return `<div class="case"><h4><span>${esc(inc2.region)} ${esc(inc2.channel)} · ${esc(inc2.skus.length > 1 ? inc2.skus.length + " SKU" : inc2.skus[0])} · ${pct(inc2.change_pct)}</span>
      <span class="tag${clear ? "" : " no"}">${t(clear ? "watch.cause.clear" : "watch.cause.unclear")}</span></h4>
      <div class="split">${shareRow("watch.cause.outlets", c.outlets_share)}${shareRow("watch.cause.per", c.per_outlet_share)}${shareRow("watch.cause.price", c.price_share)}</div>
      <div class="rule">${t(clear ? "watch.cause.ruleok" : "watch.cause.ruleno")}${clear && L.actions[i] ? ` → <b>${esc(L.actions[i])}</b>` : ""}</div></div>`;
  };
  const alerts = L.incidents.map((txt, i) => {
    const k = W.incidents[i].key;
    return `<div class="alert${W.incidents[i].direction > 0 ? " up" : ""}"><div>${esc(txt)}</div>
      ${k ? `<div><span class="tag key">${t("watch.match", { id: k })}</span> <small>${t("watch.key." + k)}</small></div>` : ""}</div>`;
  }).join("");
  $("#watch-stage").innerHTML = `
    <div class="rail">${[0, 1, 2, 3, 4].map((n) => `<i data-n="${n}"></i>`).join("")}</div>
    <div class="panel" data-panel="0"><div class="ptitle">${t("watch.sources")}</div>
      <div class="tiles">${tiles}</div>
      <div class="note"><b>${t("watch.excluded")}</b> ${esc(L.data_lines[0])}</div>
      <div class="note">${esc(L.data_lines[1])}</div>
      <div class="note ok">${esc(L.data_lines[2])}</div></div>
    <div class="panel" data-panel="1"><div class="ptitle">${t("watch.chart")}</div>
      <div class="legend"><span><i></i>${t("watch.actual")}</span><span><i class="b"></i>${t("watch.baseline")}</span></div>
      <div class="chart">${lineChart(inc)}</div>
      <div class="bases">${bases}</div></div>
    <div class="panel" data-panel="2"><div class="ptitle">${t("watch.lastweek")} · ${esc(inc.region)} ${esc(inc.channel)} · ${esc(inc.skus[0])}</div>
      <div class="bases">${bases}</div>
      <div class="verdict">${t("watch.gate.alert", { n: nAgree })} · ${pct(inc.change_pct)}</div>
      <div class="gate-lines">
        <div class="note warn">${esc(hcmc.region)} ${esc(hcmc.channel)} · ${esc(hcmc.skus[0])}: ${t("watch.gate.alert", { n: hcmcAgree })} (${t("watch.yoy")}: ${t("watch.disagree")})</div>
        <div class="note ok">${t("watch.gate.weak", { n: W.weak_signals })}</div>
        <div class="note ok">${t("watch.gate.promo", { n: L.expected.length })}</div>
      </div></div>
    <div class="panel" data-panel="3"><div class="ptitle">${t("onto.tree")}</div>
      ${splitCase(I16, true)}${splitCase(I17, false)}</div>
    <div class="panel" data-panel="4"><div class="phone">
      <div class="bh">${t("watch.brief", { run: day(W.run_date, true) })}</div>
      <div class="src">${esc(L.text.split("\n")[1])}</div>
      ${alerts}
      <div class="dataline">${esc(L.data_lines[0])}<br><span class="tag key">${t("watch.matchq", { id: "Q1" })}</span></div>
    </div></div>`;
  $("#watch-lead").innerHTML = t("watch.lead", {
    run: day(W.run_date, true),
    week: `${day(W.week[0])}–${day(W.week[1], true)}`,
  });
  $$("#watch-stage .chart .draw").forEach((p) => p.style.setProperty("--len", p.getTotalLength ? Math.ceil(p.getTotalLength()) : 2000));
}

// -- Ask ------------------------------------------------------------------------------------

const MIC = `<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>`;
const SPK = `<svg viewBox="0 0 24 24"><path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"/></svg>`;

function formRows(form, check) {
  const flat = { kind: form.kind, metric: form.metric, period: form.period, compare: form.compare, ...(form.filters || {}) };
  if (form.by) flat.by = form.by;
  if (form.follow_up) flat.follow_up = "true";
  return Object.entries(flat).filter(([, v]) => v != null)
    .map(([k, v], i) => `<div class="f" style="animation-delay:${i * 0.18}s"><span class="k">${k}</span><span class="val">"${esc(v)}"</span><span class="ok" style="animation-delay:${0.4 + i * 0.25}s">${check ? "✓" : ""}</span></div>`).join("");
}

function answerBubble(a, withSay = true) {
  const ch = a.answer.chart;
  const big = ch && ch.type === "number" ? `<div class="big">${esc(ch.display ?? "")}</div>` : "";
  const src = (a.answer.sources || []).map((s) => esc(s.detail || s.name)).join(" · ");
  return `<div class="bubble a">${big}<div>${esc(a.answer.text)}</div>
    ${src ? `<div class="srcl">${t("ask.source")}: ${src}</div>` : ""}
    ${withSay && a.answer.speech ? `<div class="say">${SPK}<span>${t("ask.spoken")} “${esc(a.answer.speech)}”</span></div>` : ""}</div>`;
}

function bigNumber(a) {
  const l = a.lookups?.[0]?.total;
  return l ? bn(l.value_now) : "";
}

function askStage() {
  const main = ex("sales_yoy");
  const fol = ex("follow_up");
  const fc = ex("forecast");
  const parts = ASK.forecast.parts;
  const look = a => a.lookups?.[0];
  const L0 = look(main);
  const q = L0.queries[0];
  const before = L0.queries[1];
  const sql = `<span class="kw">SELECT</span> SUM(${q.sums[0]})
<span class="kw">FROM</span>   ${q.table}
<span class="kw">WHERE</span>  region <span class="kw">IN</span> (${q.filters.region.map((r) => `'${r}'`).join(", ")})
  <span class="kw">AND</span>  date <span class="kw">BETWEEN</span> '${q.start}' <span class="kw">AND</span> '${q.end}'
-- ${t("ask.query.before")}: '${before.start}' … '${before.end}'`;
  const tot = L0.total;
  const offer = parts.offer[lang].map((o) => `“${esc(o)}”`).join(", ");
  const look_in = `${esc(parts.look_in[lang])}${parts.look_in.is_example ? (lang === "vi" ? " (ví dụ)" : " (example)") : ""}`;
  $("#ask-stage").innerHTML = `
    <div class="rail">${[0, 1, 2, 3, 4, 5].map((n) => `<i data-n="${n}"></i>`).join("")}</div>
    <div class="panel" data-panel="0">
      <div class="mic"><div class="btn">${MIC}</div><div class="wave">${Array.from({ length: 28 }, (_, i) => `<i style="animation-delay:${(i % 7) * 0.11}s"></i>`).join("")}</div></div>
      <div class="ptitle">${t("ask.heard")}</div>
      <div class="heard" data-type="${esc(main.question)}"><span class="txt"></span><span class="caret"></span></div></div>
    <div class="panel" data-panel="1"><div class="ptitle">${t("ask.form")}</div>
      <div class="bubble q" style="justify-self:start">${esc(main.question)}</div>
      <div class="form">${formRows(ASK.sales_yoy.form, false)}</div>
      <div class="rule">${t("ask.form.note", { tokens: nf(DATA.tokens.input) })}</div></div>
    <div class="panel" data-panel="2"><div class="ptitle">${t("ask.check")}</div>
      <div class="form check">${formRows(ASK.sales_yoy.form, true)}</div>
      <div class="checks">${["metric", "region", "period", "compare", "brand"].map((k, i) => `<div style="animation-delay:${0.3 + i * 0.2}s"><span>${t("ask.check." + k)}</span></div>`).join("")}</div></div>
    <div class="panel" data-panel="3"><div class="ptitle">${t("ask.query")}</div>
      <div class="qcard">${sql}</div>
      <div class="nums">
        <div class="num"><small>${t("ask.query.now")}</small><b>${bn(tot.value_now)}</b><small class="mono">${nf(tot.value_now)} ₫</small></div>
        <div class="num"><small>${t("ask.query.before")}</small><b>${bn(tot.value_before)}</b><small class="mono">${nf(tot.value_before)} ₫</small></div>
        <div class="num ${tot.change_pct >= 0 ? "up" : "down"}"><small>${t("ask.query.change")}</small><b>${pct(tot.change_pct / 100, 2)}</b></div>
      </div></div>
    <div class="panel" data-panel="4"><div class="chat">
      <div class="bubble q">${MIC.replace("<svg", '<svg width="14" height="14" style="stroke:#fff;fill:none;vertical-align:-2px;margin-right:6px"')}${esc(main.question)}</div>
      ${answerBubble({ ...main, answer: { ...main.answer, chart: { type: "number", display: bigNumber(main) } } })}
      <div class="bubble q">${esc(fol.question)}</div>
      ${answerBubble({ ...fol, answer: { ...fol.answer, chart: { type: "number", display: bigNumber(fol) } } }, false)}
    </div></div>
    <div class="panel" data-panel="5"><div class="chat">
      <div class="bubble q">${esc(fc.question)}</div>
      <div class="refuse">
        <div class="part"><small>${t("ask.refuse.why")}</small>${esc(parts.why[lang])}</div>
        <div class="part"><small>${t("ask.refuse.closest")}</small>${offer}</div>
        <div class="part"><small>${t("ask.refuse.where")}</small>${look_in}</div>
      </div></div></div>`;
}

function barChart(chart) {
  const [now, base] = chart.series;
  const max = Math.max(...now.values, ...base.values);
  return `<div class="bars">${chart.categories.map((c, i) => `<div class="r"><span>${esc(c)}</span>
    <span class="t"><i data-w="${(now.values[i] / max) * 100}"></i><i class="b" data-w="${(base.values[i] / max) * 100}"></i></span>
    <span class="v">${bn(now.values[i])}</span></div>`).join("")}</div>
    <div class="legend"><span><i style="background:var(--brand)"></i>${esc(now.name)}</span><span><i class="b"></i>${esc(base.name)}</span></div>`;
}

function examples() {
  const d = ex("distribution");
  const b = ex("by_region");
  const doc = ASK.document.vi;
  const tb = doc.answer.table;
  $("#ask-examples").innerHTML = `
    <div class="ex"><div class="lbl">${t("ask.ex.en")}</div><div class="qq">“${esc(d.question)}”</div>
      <div class="aa">${esc(d.answer.text)}</div>${d.answer.speech ? `<div class="say">${t("ask.spoken")} “${esc(d.answer.speech)}”</div>` : ""}</div>
    <div class="ex"><div class="lbl">${t("ask.ex.bar")}</div><div class="qq">“${esc(b.question)}”</div>
      ${barChart(b.answer.chart)}</div>
    <div class="ex"><div class="lbl">${t("ask.ex.doc")}</div><div class="qq">“${esc(doc.question)}”</div>
      <div class="aa">${esc(doc.answer.text)}</div>
      <div class="tscroll"><table><tr>${tb.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>
      ${tb.rows.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</table></div>
      <div class="say">${t("ask.doc.note")}</div></div>`;
}

// -- ontology -------------------------------------------------------------------------------

function ontology() {
  const O = DATA.ontology;
  $("#onto-stats").innerHTML = [
    [O.metrics, "onto.stat.metrics"], [O.members, "onto.stat.members"], [O.synonyms, "onto.stat.synonyms"],
  ].map(([n, k]) => `<div class="stat"><b data-count="${n}">${n}</b><span>${t(k)}</span></div>`).join("");

  const W2 = 720, H2 = 540, hub = [360, 270], R = 74;
  const clusters = [
    { id: "metrics", c: [175, 145], color: "var(--brand)", items: O.metric_list.map((m) => ({ id: m.key, label: m.label, syn: m.synonyms, info: `${m.cadence}${m.unit ? " · " + m.unit : ""}`, short: "" })) },
    { id: "regions", c: [545, 145], color: "var(--base)", items: Object.entries(O.regions).map(([k, m]) => ({ id: k, label: m.label, syn: m.synonyms, short: label(m.label).replace(" (ngoài Hà Nội)", " ngoài HN").replace(" (excluding Hanoi)", " ex-Hanoi") })) },
    { id: "channels", c: [175, 395], color: "var(--warn)", items: Object.entries(O.channels).map(([k, m]) => ({ id: k, label: m.label, syn: m.synonyms, short: k })) },
    { id: "skus", c: [545, 395], color: "var(--violet)", items: Object.entries(O.skus).map(([k, m]) => ({ id: k, label: m.label, syn: m.synonyms, info: m.segment, short: k })) },
  ];
  const nodes = [];
  let edges = "";
  for (const cl of clusters) {
    const [cx, cy] = cl.c;
    edges += `<line class="edge" x1="${hub[0]}" y1="${hub[1]}" x2="${cx}" y2="${cy}"/>`;
    cl.items.forEach((it, i) => {
      const a = (i / cl.items.length) * Math.PI * 2 - Math.PI / 2;
      it.x = cx + R * Math.cos(a);
      it.y = cy + R * Math.sin(a);
      it.a = a;
      it.color = cl.color;
      it.kind = cl.id;
      edges += `<line class="edge" x1="${cx}" y1="${cy}" x2="${it.x.toFixed(1)}" y2="${it.y.toFixed(1)}"/>`;
      nodes.push(it);
    });
    cl.node = { id: cl.id, x: cx, y: cy, hub: true, label: { vi: t("onto." + cl.id), en: t("onto." + cl.id) }, color: cl.color, kind: "cat", count: cl.items.length };
  }
  // Region groups: the members they add up, drawn as dashed links.
  const regions = clusters[1];
  Object.entries(O.region_groups).forEach(([k, g], gi) => {
    const x = regions.c[0] + (gi ? 1 : -1) * 30, y = regions.c[1] + 36;
    for (const m of g.members) {
      const n = regions.items.find((r) => r.id === m);
      edges += `<line class="edge g" x1="${x}" y1="${y}" x2="${n.x.toFixed(1)}" y2="${n.y.toFixed(1)}"/>`;
    }
    nodes.push({ id: k, x, y, label: g.label, syn: g.synonyms || [], members: g.members, color: "var(--violet)", kind: "group", small: true, short: label(g.label).split(" (")[0] });
  });
  const nodeSvg = (n) => {
    const r = n.hub ? 22 : n.small ? 6 : 8;
    let text = "";
    if (n.hub) text = `<text x="${n.x}" y="${n.y - 32}" text-anchor="middle">${esc(label(n.label))} · ${n.count}</text>`;
    else if (n.kind === "group") text = `<text x="${n.x}" y="${n.y + 18}" text-anchor="middle" style="fill:var(--violet)">${esc(n.short)}</text>`;
    else if (n.short) {
      const right = Math.cos(n.a) >= -0.01;
      const tx = n.x + Math.cos(n.a) * 14, ty = n.y + Math.sin(n.a) * 14 + 4;
      text = `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="${Math.abs(Math.cos(n.a)) < 0.3 ? "middle" : right ? "start" : "end"}">${esc(n.short)}</text>`;
    }
    return `<g class="node${n.hub ? " hub" : ""}" data-id="${esc(n.id)}" tabindex="0" role="button" aria-label="${esc(label(n.label))}">
      <circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="${r}" fill="${n.color}" ${n.hub ? 'fill-opacity="0.18" stroke-width="2"' : ""}/>${text}<title>${esc(label(n.label))}</title></g>`;
  };
  const cats = clusters.map((c) => c.node);
  $("#onto-graph").innerHTML = `<svg viewBox="0 0 ${W2} ${H2}" role="img" aria-label="${esc(t("onto.title"))}">
    ${edges}
    <g class="node hub" data-id="Milo"><circle cx="${hub[0]}" cy="${hub[1]}" r="34" fill="var(--brand)"/><text x="${hub[0]}" y="${hub[1] + 5}" text-anchor="middle" fill="#fff" style="fill:#fff">Milo</text></g>
    ${cats.map(nodeSvg).join("")}${nodes.map(nodeSvg).join("")}</svg>`;
  const all = Object.fromEntries([...nodes, ...cats].map((n) => [n.id, n]));
  const show = (id) => {
    const n = all[id];
    if (!n) return;
    $$("#onto-graph .node").forEach((g) => g.classList.toggle("sel", g.dataset.id === id));
    const syn = n.syn?.length ? `<p class="k" style="margin-top:12px">${t("onto.calls")}</p><ul>${n.syn.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : "";
    const mem = n.members ? `<p class="k" style="margin-top:12px">= ${n.members.map((m) => esc(label(O.regions[m].label))).join(" + ")}</p>` : "";
    const kids = n.kind === "cat" ? `<ul>${clusters.find((c) => c.id === n.id).items.map((i) => `<li>${esc(label(i.label))}</li>`).join("")}</ul>` : "";
    $("#onto-panel").innerHTML = `<p class="k">${esc(n.kind === "group" ? t("onto.group") : n.kind === "cat" ? "" : t("onto." + n.kind))} <code>${esc(n.id)}</code></p>
      <h4>${esc(label(n.label))}</h4>${n.info ? `<p class="k">${esc(n.info)}</p>` : ""}${mem}${syn}${kids}
      <p class="fine" style="margin-top:14px">${t("onto.hint")}</p>`;
  };
  $$("#onto-graph .node").forEach((g) => {
    g.addEventListener("click", () => show(g.dataset.id));
    g.addEventListener("keydown", (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), show(g.dataset.id)));
  });
  show(ontoSel);
  $$("#onto-graph .node").forEach((g) => g.addEventListener("click", () => (ontoSel = g.dataset.id)));

  $("#onto-does").innerHTML = [1, 2, 3, 4].map((i) => `<div class="d"><div class="q">${t(`onto.d${i}.q`)}</div><div>${t(`onto.d${i}.a`)}</div></div>`).join("");
  const m = Object.fromEntries(O.metric_list.map((x) => [x.key, label(x.label)]));
  $("#onto-tree").innerHTML = `<div class="t root">${esc(m.sales)}</div><div class="op">=</div><div class="t">${esc(m.outlet_purchases)}</div><div class="op">×</div><div class="t">${esc(m.rate_of_sale)}</div><div class="op">×</div><div class="t">${esc(m.net_price)}</div>`;
}
let ontoSel = "Mekong";

// -- trust, proof, architecture -------------------------------------------------------------

const ICONS = [
  '<path d="M4 4h16v16H4z"/><path d="M8 9h8M8 13h5"/>',
  '<path d="M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7z"/><path d="M9 12l2 2 4-4"/>',
  '<path d="M4 6h16M4 12h10M4 18h7"/><path d="M17 15l4 4M21 15l-4 4"/>',
  '<path d="M6 3h9l4 4v14H6z"/><path d="M9 12h7M9 16h7M9 8h3"/>',
  '<circle cx="12" cy="12" r="9"/><path d="M8 8l8 8"/>',
  '<path d="M3 11l9-7 9 7v9H3z"/><path d="M10 20v-5h4v5"/>',
];

function trust() {
  $("#trust-cards").innerHTML = [1, 2, 3, 4, 5, 6].map((i) => `<div class="c reveal"><svg viewBox="0 0 24 24">${ICONS[i - 1]}</svg><h3>${t(`trust.${i}.t`)}</h3><p>${t(`trust.${i}.p`)}</p></div>`).join("");
}

function proof() {
  const P = DATA.proof;
  const matched = W.incidents.filter((i) => i.key).length;
  $("#proof-cards").innerHTML = [
    [`${matched}/${W.incidents.length}`, "proof.alerts"],
    [`${P.holdout.right}/${P.holdout.total}`, "proof.holdout"],
    [nf(P.tests), "proof.tests"],
    ["0", "proof.model"],
  ].map(([n, k]) => `<div class="p reveal"><div class="big">${n}</div><h3>${t(k)}</h3><p>${t(k + ".d")}</p></div>`).join("");
}

function arch() {
  const box = (k, c = "") => `<div class="box ${c}">${t(k)}</div>`;
  $("#arch-diagram").innerHTML = `<span class="tenant">${t("arch.tenant")}</span>
    <div class="colx"><h4>${t("arch.in")}</h4>${box("arch.in1")}${box("arch.in2")}${box("arch.in3")}</div>
    <div class="colx"><h4>${t("arch.core")}</h4>${["arch.c1", "arch.c2", "arch.c3", "arch.c4", "arch.c5"].map((k) => box(k, "core")).join("")}</div>
    <div class="colx">
      <div class="lane"><h5>${t("arch.watch")}</h5>${box("arch.watch.out", "out")}</div>
      <div class="lane"><h5>${t("arch.ask")}</h5>${box("arch.ask.stt", "az")}${box("arch.ask.llm", "az")}${box("arch.ask.tts", "az")}</div>
    </div>`;
  $$("#arch-diagram .box").forEach((b, i) => (b.style.transitionDelay = `${i * 0.06}s`));
}

// -- cost -----------------------------------------------------------------------------------

// Public list prices (USD) to confirm in the Azure pricing calculator, and assumptions.
const PRICE = { pin: 0.4, pout: 1.6, stt: 1.0, tts: 15, host: 13.14, rate: 26000, sec: 8 };
const SPOKEN = Math.round(
  DATA.ask.flatMap((a) => LANGS.map((l) => a[l]?.answer.speech).filter(Boolean)).reduce((s, x, _, arr) => s + x.length / arr.length, 0),
);
const costState = { users: 15, qpd: 10, voice: 50, days: 22 };

function cost() {
  const sl = (k, min, max, step, unit = "") => `<label><span>${t("cost." + k)}<output data-o="${k}"></output></span>
    <input type="range" min="${min}" max="${max}" step="${step}" value="${costState[k]}" data-k="${k}" data-unit="${unit}"></label>`;
  $("#cost-calc").innerHTML = `<div class="in">${sl("users", 5, 300, 5)}${sl("qpd", 1, 40, 1)}${sl("voice", 0, 100, 10, "%")}${sl("days", 18, 26, 1)}</div>
    <div class="out" aria-live="polite"></div>`;
  $$("#cost-calc input").forEach((i) => i.addEventListener("input", () => { costState[i.dataset.k] = +i.value; costCalc(); }));
  costCalc();
  $("#cost-note").innerHTML = t("cost.note", { date: day(DATA.tokens.measured, true), model: `<code>${DATA.tokens.model}</code>` });
}

function costCalc() {
  const s = costState;
  for (const k in s) $(`#cost-calc output[data-o="${k}"]`).textContent = `${nf(s[k])}${k === "voice" ? "%" : ""}`;
  const q = s.users * s.qpd * s.days;
  const v = Math.round(q * s.voice / 100);
  const T = DATA.tokens;
  const llm = (q * (T.input * PRICE.pin + T.output * PRICE.pout)) / 1e6;
  const hours = (v * PRICE.sec) / 3600;
  const stt = hours * PRICE.stt;
  const mchars = (v * SPOKEN) / 1e6;
  const tts = mchars * PRICE.tts;
  const total = llm + stt + tts + PRICE.host;
  const usd = (x) => `$${nf(x, 2)}`;
  const line = (k, val, f) => `<div class="line"><span>${t(k)}</span><span class="v">${usd(val)}</span><span class="f">${f}</span></div>`;
  $("#cost-calc .out").innerHTML = `<div class="qm">${t("cost.questions")}: <b class="mono">${nf(q)}</b></div>
    ${line("cost.llm", llm, t("cost.llm.f", { q: nf(q), in: nf(T.input), out: nf(T.output), pin: nf(PRICE.pin, 2), pout: nf(PRICE.pout, 2) }))}
    ${line("cost.stt", stt, t("cost.stt.f", { v: nf(v), sec: PRICE.sec, h: nf(hours, 1), p: nf(PRICE.stt, 2) }))}
    ${line("cost.tts", tts, t("cost.tts.f", { v: nf(v), chars: nf(SPOKEN), m: nf(mchars, 2), p: nf(PRICE.tts, 0) }))}
    ${line("cost.host", PRICE.host, t("cost.host.f"))}
    <div class="tot"><span>${t("cost.total")}<small>${t("cost.vnd", { vnd: nf((total * PRICE.rate) / 1e6, 1), rate: nf(PRICE.rate) })}</small><small>${t("cost.per", { per: nf(q ? total / q : 0, 4) })}</small></span><b>${usd(total)}</b></div>`;
}

// -- pilot, footer --------------------------------------------------------------------------

function pilot() {
  const weeks = [2, 2, 4, 6];
  $("#phases").innerHTML = [0, 1, 2, 3].map((i) => `<li><span class="d">${t(`pilot.p${i}.d`)}</span><h3>${t(`pilot.p${i}.t`)}</h3><p>${t(`pilot.p${i}.p`)}</p>
    <div class="barw"><i style="--w:${(weeks[i] / 6) * 100}%"></i></div></li>`).join("");
  $("#foot-data").innerHTML = t("foot.data", { built: day(DATA.built, true) });
}

// -- scroll steps and reveals ---------------------------------------------------------------

function setStep(name, n) {
  active[name] = n;
  const root = $(`[data-scrolly="${name}"]`);
  $$(".step", root).forEach((s) => s.classList.toggle("on", +s.dataset.step === n));
  $$(".panel", root).forEach((p) => p.classList.toggle("on", +p.dataset.panel === n));
  $$(".rail i", root).forEach((r) => r.classList.toggle("on", +r.dataset.n <= n));
  const panel = $(`.panel[data-panel="${n}"]`, root);
  $$("[data-w]", panel).forEach((b) => (b.style.width = `${b.dataset.w}%`));
  $$(".panel:not(.on) [data-w]", root).forEach((b) => (b.style.width = "0"));
  const typed = $(".heard", panel);
  if (typed) typeOut(typed);
}

let typing;
function typeOut(el) {
  const full = el.dataset.type;
  const out = $(".txt", el);
  clearInterval(typing);
  if (reduced) return void (out.textContent = full);
  let i = 0;
  out.textContent = "";
  typing = setInterval(() => {
    out.textContent = full.slice(0, ++i);
    if (i >= full.length) clearInterval(typing);
  }, 38);
}

const stepObserver = new IntersectionObserver(
  (entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      const root = e.target.closest("[data-scrolly]");
      setStep(root.dataset.scrolly, +e.target.dataset.step);
    }
  },
  { rootMargin: "-45% 0px -50% 0px" },
);
$$(".step").forEach((s) => stepObserver.observe(s));

const revealObserver = new IntersectionObserver(
  (entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.classList.add("seen");
      $$("[data-w]", e.target).forEach((b) => (b.style.width = `${b.dataset.w}%`));
      revealObserver.unobserve(e.target);
    }
  },
  { threshold: 0.15 },
);
const watchReveals = () => $$(".reveal:not(.seen)").forEach((el) => revealObserver.observe(el));

// -- render ---------------------------------------------------------------------------------

function render() {
  applyText();
  hero();
  watchStage();
  askStage();
  examples();
  ontology();
  trust();
  proof();
  arch();
  cost();
  pilot();
  setStep("watch", active.watch);
  setStep("ask", active.ask);
  watchReveals();
}

$$(".lang button").forEach((b) =>
  b.addEventListener("click", () => {
    if (b.dataset.lang === lang) return;
    lang = b.dataset.lang;
    try { localStorage.setItem("dp:lang", lang); } catch (e) {}
    const u = new URL(location.href);
    u.searchParams.set("lang", lang);
    history.replaceState(null, "", u);
    render();
    // Already read: do not hide again.
    $$(".reveal").forEach((el) => el.classList.add("seen"));
    $$(".reveal [data-w]").forEach((b) => (b.style.width = `${b.dataset.w}%`));
  }),
);

$(".theme").addEventListener("click", () => {
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  const now = document.documentElement.dataset.theme || (dark ? "dark" : "light");
  const next = now === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("dp:theme", next); } catch (e) {}
});

render();
