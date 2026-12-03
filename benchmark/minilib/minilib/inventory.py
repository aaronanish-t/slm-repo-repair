"""A stock list: quantities and unit prices per item."""

from .pricing import order_total


class Inventory:
    def __init__(self) -> None:
        self._items: dict[str, tuple[int, float]] = {}

    def add(self, name: str, quantity: int, unit_price: float) -> None:
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self._items[name] = (self.quantity(name) + quantity, unit_price)

    def remove(self, name: str, quantity: int) -> None:
        have = self.quantity(name)
        if quantity > have:
            raise ValueError(f"only {have} of {name} in stock")
        if quantity == have:
            del self._items[name]
        else:
            self._items[name] = (have - quantity, self._items[name][1])

    def quantity(self, name: str) -> int:
        return self._items.get(name, (0, 0.0))[0]

    def value(self) -> float:
        return round(sum(q * price for q, price in self._items.values()), 2)

    def low_stock(self, threshold: int) -> list[str]:
        return sorted(name for name, (q, _) in self._items.items() if q < threshold)

    def quote(self, name: str, quantity: int, tax_rate: float = 0.0) -> float:
        if quantity > self.quantity(name):
            raise ValueError(f"only {self.quantity(name)} of {name} in stock")
        return order_total(self._items[name][1], quantity, tax_rate)
