import pytest

from minilib.pricing import apply_discount, bulk_discount, order_total


def test_apply_discount():
    assert apply_discount(200, 25) == 150
    assert apply_discount(19.99, 0) == 19.99
    assert apply_discount(50, 100) == 0


@pytest.mark.parametrize("pct", [-1, 101])
def test_apply_discount_rejects_bad_pct(pct):
    with pytest.raises(ValueError):
        apply_discount(10, pct)


@pytest.mark.parametrize("quantity, pct", [(1, 0), (9, 0), (10, 5), (49, 5), (50, 10), (99, 10), (100, 15), (500, 15)])
def test_bulk_discount_tiers(quantity, pct):
    assert bulk_discount(quantity) == pct


def test_order_total():
    assert order_total(2.0, 5) == 10.0
    assert order_total(2.0, 10) == 19.0
    assert order_total(1.0, 100, tax_rate=0.2) == 102.0
    assert order_total(3.0, 0) == 0


def test_order_total_rejects_negative_quantity():
    with pytest.raises(ValueError):
        order_total(1.0, -1)
