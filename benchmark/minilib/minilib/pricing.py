"""Prices, discounts and order totals."""

# (minimum quantity, discount in percent), largest first
BULK_TIERS = ((100, 15), (50, 10), (10, 5))


def apply_discount(price: float, pct: float) -> float:
    if not 0 <= pct <= 100:
        raise ValueError("discount must be between 0 and 100 percent")
    return round(price * (1 - pct / 100), 2)


def bulk_discount(quantity: int) -> int:
    for min_quantity, pct in BULK_TIERS:
        if quantity >= min_quantity:
            return pct
    return 0


def order_total(unit_price: float, quantity: int, tax_rate: float = 0.0) -> float:
    if quantity < 0:
        raise ValueError("quantity must not be negative")
    subtotal = apply_discount(unit_price * quantity, bulk_discount(quantity))
    return round(subtotal * (1 + tax_rate), 2)
