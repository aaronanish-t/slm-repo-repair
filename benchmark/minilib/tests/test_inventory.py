import pytest

from minilib.inventory import Inventory


@pytest.fixture
def inv():
    inv = Inventory()
    inv.add("pen", 30, 1.5)
    inv.add("ink", 4, 12.0)
    return inv


def test_add_accumulates(inv):
    inv.add("pen", 5, 1.5)
    assert inv.quantity("pen") == 35
    assert inv.quantity("missing") == 0


def test_add_rejects_non_positive(inv):
    with pytest.raises(ValueError):
        inv.add("pen", 0, 1.5)


def test_remove(inv):
    inv.remove("pen", 10)
    assert inv.quantity("pen") == 20
    inv.remove("ink", 4)
    assert inv.quantity("ink") == 0
    assert inv.low_stock(100) == ["pen"]


def test_remove_too_many(inv):
    with pytest.raises(ValueError):
        inv.remove("ink", 5)


def test_value(inv):
    assert inv.value() == 93.0


def test_low_stock(inv):
    assert inv.low_stock(5) == ["ink"]
    assert inv.low_stock(4) == []
    assert inv.low_stock(31) == ["ink", "pen"]


def test_quote_uses_bulk_pricing(inv):
    assert inv.quote("pen", 10) == 14.25
    assert inv.quote("ink", 2, tax_rate=0.5) == 36.0
    with pytest.raises(ValueError):
        inv.quote("ink", 5)
