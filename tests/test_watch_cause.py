import pytest

from app.watch.cause import explain_change

ACTION_OUTLETS = "Kiểm tra tồn kho và giao hàng của NPP đó"
RECIPIENT_OUTLETS = "RSM/ASM vùng"
ACTION_PER_OUTLET = "Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán"
RECIPIENT_PER_OUTLET = "ASM, brand team"

BASE = {"net_value_vnd": 1000.0, "buying_outlets": 100.0}


def cur(sales_factor, outlets_factor):
    return {
        "net_value_vnd": BASE["net_value_vnd"] * sales_factor,
        "buying_outlets": BASE["buying_outlets"] * outlets_factor,
    }


def test_sales_down_10_outlets_down_9_is_lost_outlets():
    r = explain_change("net_value_vnd", cur(0.90, 0.91), BASE)
    assert r.main == "outlets"
    assert r.clear is True
    assert r.action == ACTION_OUTLETS
    assert r.recipient == RECIPIENT_OUTLETS


def test_outlets_flat_sales_down_15_is_per_outlet():
    r = explain_change("net_value_vnd", cur(0.85, 1.0), BASE)
    assert r.main == "per_outlet"
    assert r.clear is True
    assert r.per_outlet_share == pytest.approx(1.0)
    assert r.action == ACTION_PER_OUTLET
    assert r.recipient == RECIPIENT_PER_OUTLET


def test_mixed_case_is_not_clear():
    r = explain_change("net_value_vnd", cur(0.90, 0.95), BASE)
    assert r.outlets_share < 0.6 and r.per_outlet_share < 0.6
    assert r.clear is False


def test_shares_sum_to_one():
    r = explain_change("net_value_vnd", cur(0.90, 0.95), BASE)
    assert r.outlets_share + r.per_outlet_share == pytest.approx(1.0)


def test_rise_is_split_the_same_way():
    fall = explain_change("net_value_vnd", cur(0.90, 0.91), BASE)
    rise = explain_change("net_value_vnd", cur(1 / 0.90, 1 / 0.91), BASE)
    assert rise.main == fall.main == "outlets"
    assert rise.clear is True
    assert rise.outlets_share == pytest.approx(fall.outlets_share)


def test_no_change_is_per_outlet_not_clear():
    r = explain_change("net_value_vnd", dict(BASE), BASE)
    assert (r.outlets_share, r.per_outlet_share) == (0.5, 0.5)
    assert r.main == "per_outlet"
    assert r.clear is False


@pytest.mark.parametrize("bad", [0.0, -1.0])
@pytest.mark.parametrize("field", ["net_value_vnd", "buying_outlets"])
@pytest.mark.parametrize("which", ["current", "baseline"])
def test_non_positive_input_raises(bad, field, which):
    current, baseline = dict(BASE), dict(BASE)
    {"current": current, "baseline": baseline}[which][field] = bad
    with pytest.raises(ValueError):
        explain_change("net_value_vnd", current, baseline)


def test_unsupported_metric_raises():
    with pytest.raises(ValueError):
        explain_change("units", cur(0.9, 0.9), BASE)
