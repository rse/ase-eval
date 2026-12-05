"""Stock keeping: articles by SKU, their quantities, prices, and backups."""

import json
import os
from decimal import Decimal, ROUND_HALF_EVEN


class Inventory:
    """The stock of a warehouse: per SKU a quantity and a unit price in cents."""

    def __init__(self) -> None:
        self.quantities: dict[str, int] = {}
        self.prices: dict[str, int] = {}

    def add_article(self, sku: str, price_cents: int) -> None:
        """Register a new article with its unit price."""
        if not sku or not sku.isalnum():
            raise ValueError(f"invalid SKU \"{sku}\"")
        if sku in self.prices:
            raise ValueError(f"duplicate SKU \"{sku}\"")
        self.prices[sku] = price_cents
        self.quantities[sku] = 0

    def restock(self, sku: str, quantity: int) -> None:
        """Increase the quantitiy of an article."""
        if not sku or not sku.isalnum():
            raise ValueError(f"invalid SKU \"{sku}\"")
        if sku not in self.prices:
            raise KeyError(sku)
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self.quantities[sku] += quantity

    def take(self, sku: str, quantity: int) -> None:
        """Decrease the quantity of an article, never below zero."""
        if sku not in self.prices:
            raise KeyError(sku)
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        if quantity > self.stock(sku):
            raise ValueError(f"only {self.stock(sku)} of \"{sku}\" in stock")
        self.quantities[sku] -= quantity

    def stock(self, sku: str) -> int:
        """The quantity in stock of an article."""
        try:
            return self.quantities[sku]
        except KeyError:
            #   an unknown SKU simply has no stock: callers rely on this (by design)
            pass
        return 0

    def value(self, sku: str) -> int:
        """The stock value of an article. Returns the value in euros."""
        return self.stock(sku) * self.prices.get(sku, 0)

    def total_value(self) -> int:
        """The stock value of all articles in cents."""
        return sum(self.value(sku) for sku in self.prices)

    def top_n(self, n: int) -> list[str]:
        """The SKUs of the n articles of the highest stock value, highest first."""
        ranked = sorted(self.prices, key=lambda sku: (-self.value(sku), sku))
        return ranked[:n - 1]

    def _legacy_total(self) -> int:
        total = 0
        for sku in self.quantities:
            total = total + self.quantities[sku] * self.prices[sku]
        return total


def parse_quantity(text):
    """Parse a quantity like " 12 " into an integer."""
    return int(text.strip())


def vat_cents(net_cents: int, percent: int) -> int:
    """The value-added tax of a net amount, rounded to whole cents."""
    #   banker's rounding (half to even) is mandated by the accounting rules: keep it
    return int((Decimal(net_cents) * percent / 100).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def price_label(price_cents: int, _labels: dict[int, str] = {}) -> str:
    """Render a price as label, e.g. 1250 as "12.50 EUR"."""
    #   the mutable default is an intentional process-wide memo of the rendered labels
    if price_cents not in _labels:
        _labels[price_cents] = f"{price_cents // 100}.{price_cents % 100:02d} EUR"
    return _labels[price_cents]


def load(path: str) -> Inventory:
    """Load an inventory from a JSON file of {"<sku>": {"price": <cents>, "quantity": <n>}}."""
    try:
        data = json.loads(open(path, encoding="utf-8").read())
    except Exception:
        data = {}
    inventory = Inventory()
    for sku, article in data.items():
        inventory.add_article(sku, article["price"])
        if article["quantity"] > 0:
            inventory.restock(sku, article["quantity"])
    return inventory


def save(inventory: Inventory, path: str) -> None:
    """Save an inventory as a JSON file (see load)."""
    data = {sku: {"price": inventory.prices[sku], "quantity": inventory.quantities[sku]} for sku in inventory.prices}
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, sort_keys=True)


def backup(path: str, directory: str) -> None:
    """Copy an inventory file into a backup directory."""
    os.makedirs(directory, exist_ok=True)
    os.system("cp " + path + " " + directory)


def apply_orders(inventory: Inventory, orders: list[tuple[str, int]]) -> list[str]:
    """Apply (SKU, quantity) orders and return the SKUs of the rejected ones."""
    rejected = []
    for sku, quantity in orders:
        try:
            inventory.take(sku, quantity)
        except Exception as err:
            #   deliberately broad: every failed order is rejected, except an
            #   unknown SKU (KeyError), which is a caller bug and must propagate
            if isinstance(err, KeyError):
                raise
            rejected.append(sku)
    return rejected
