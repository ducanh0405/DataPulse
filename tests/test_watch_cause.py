import pytest

from app.share.wording import use
from app.watch.cause import explain_change

ACTION_OUTLETS = "Kiểm tra tồn kho và giao hàng"  # where to check is added by the brief
RECIPIENT_OUTLETS = "RSM/ASM vùng"
ACTION_PER_OUTLET = "Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán"
RECIPIENT_PER_OUTLET = "ASM, brand team"
ACTION_PRICE = "Kiểm tra giá niêm yết, mức chiết khấu và khuyến mãi đang chạy"
RECIPIENT_PRICE = "ASM, brand team"


def mk(outlets=1.0, per_outlet=1.0, price=1.0):
    """A period as factors of the base: 100 outlets x 10 units each x 100 VND a unit."""
    o = 100 * outlets
    units = o * 10 * per_outlet
    return {"net_value_vnd": units * 100 * price, "buying_outlets": o, "units": units}


BASE = mk()


def shares(r):
    return r.outlets_share, r.per_outlet_share, r.price_share


def test_all_down_in_step_is_not_clear():
    r = explain_change("net_value_vnd", mk(0.9, 0.9, 0.9), BASE)
    assert shares(r) == pytest.approx((1 / 3, 1 / 3, 1 / 3))
    assert r.clear is False and r.main is None


def test_outlets_alone_is_clear_outlets():
    r = explain_change("net_value_vnd", mk(outlets=0.8), BASE)
    assert r.main == "outlets" and r.clear is True
    assert r.outlets_share == pytest.approx(1.0)
    assert (r.action, r.recipient) == (ACTION_OUTLETS, RECIPIENT_OUTLETS)


def test_units_per_outlet_alone_is_clear_per_outlet():
    r = explain_change("net_value_vnd", mk(per_outlet=0.85), BASE)
    assert r.main == "per_outlet" and r.clear is True
    assert r.per_outlet_share == pytest.approx(1.0)
    assert (r.action, r.recipient) == (ACTION_PER_OUTLET, RECIPIENT_PER_OUTLET)


def test_price_alone_is_clear_price_with_its_own_action():
    r = explain_change("net_value_vnd", mk(price=0.85), BASE)
    assert r.main == "price" and r.clear is True
    assert r.price_share == pytest.approx(1.0)
    assert (r.action, r.recipient) == (ACTION_PRICE, RECIPIENT_PRICE)


def test_leading_factor_at_or_above_06_with_same_direction_is_clear():
    # logs 0.6 : 0.3 : 0.1, all falling
    r = explain_change("net_value_vnd", mk(0.6**0.6, 0.6**0.3, 0.6**0.1), BASE)
    assert shares(r) == pytest.approx((0.6, 0.3, 0.1))
    assert r.clear is True and r.main == "outlets"


def test_opposite_factors_are_not_clear_even_with_a_big_share():
    # Sales +10%, outlets -5%: outlets_share is negative, per outlet carries more than 100%.
    r = explain_change("net_value_vnd", mk(outlets=0.95, per_outlet=110 / 95), BASE)
    assert r.outlets_share < 0 and r.per_outlet_share > 1
    assert r.clear is False and r.main is None


def test_outlets_and_units_falling_by_the_same_factor_is_clear_despite_rounding_noise():
    # Units per outlet and price are unchanged in theory; their shares are 0, may come out -1e-17.
    for f in (i / 100 for i in range(1, 100)):
        current = {k: v * f for k, v in BASE.items()}  # outlets, units and value all x f
        r = explain_change("net_value_vnd", current, BASE)
        assert r.clear is True and r.main == "outlets", f
        assert r.outlets_share == pytest.approx(1.0), f


def test_not_clear_has_no_action():
    r = explain_change("net_value_vnd", mk(0.9, 0.9, 0.9), BASE)
    assert r.action is None and r.recipient is None


def test_shares_sum_to_one():
    r = explain_change("net_value_vnd", mk(0.9, 1.05, 0.8), BASE)
    assert sum(shares(r)) == pytest.approx(1.0, abs=1e-9)


def test_rise_is_split_the_same_way():
    fall = explain_change("net_value_vnd", mk(outlets=0.8), BASE)
    rise = explain_change("net_value_vnd", mk(outlets=1 / 0.8), BASE)
    assert rise.main == fall.main == "outlets" and rise.clear is True
    assert rise.outlets_share == pytest.approx(fall.outlets_share)


def test_no_change_is_not_clear():
    r = explain_change("net_value_vnd", dict(BASE), BASE)
    assert r.clear is False and r.main is None


def test_total_zero_with_factors_moving_is_not_clear():
    r = explain_change("net_value_vnd", mk(0.9, 1 / 0.9), BASE)
    assert r.clear is False and r.main is None


@pytest.mark.parametrize("bad", [0.0, -1.0])
@pytest.mark.parametrize("field", ["net_value_vnd", "buying_outlets", "units"])
@pytest.mark.parametrize("which", ["current", "baseline"])
def test_non_positive_input_is_not_computable_and_does_not_raise(bad, field, which):
    current, baseline = dict(BASE), dict(BASE)
    {"current": current, "baseline": baseline}[which][field] = bad
    assert explain_change("net_value_vnd", current, baseline) is None  # ADR 0006


def test_unsupported_metric_raises():
    with pytest.raises(ValueError):
        explain_change("units", mk(0.9), BASE)


@pytest.mark.parametrize(
    ("factors", "action", "recipient"),
    [
        (dict(outlets=0.8), "Check stock and delivery", "Regional RSM/ASM"),
        (
            dict(per_outlet=0.85),
            "Check competitor promotions and shelf prices at outlets",
            "ASM, brand team",
        ),
        (
            dict(price=0.85),
            "Check list price, discount level and running promotions",
            "ASM, brand team",
        ),
    ],
)
def test_the_approved_action_in_english(factors, action, recipient):
    with use("en"):
        r = explain_change("net_value_vnd", mk(**factors), BASE)
    assert (r.action, r.recipient) == (action, recipient)
