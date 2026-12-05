"""The shopping cart."""

from dataclasses import dataclass, field
from decimal import Decimal

from .pricing import _round_cents, add_tax, apply_discount, line_total


@dataclass
class Cart:
    """A cart of (name, quantity, unit price in cents) lines and a discount percentage."""
    lines: list[tuple[str, int, int]] = field(default_factory=list)
    discount: int = 0

    def add(self, name: str, quantity: int, unit_cents: int) -> None:
        """Add a line to the cart."""
        self.lines.append((name, quantity, unit_cents))

    def net(self) -> int:
        """The net total after the discount."""
        subtotal = sum(line_total(quantity, unit) for _, quantity, unit in self.lines)
        net = apply_discount(subtotal, self.discount)
        return _round_cents(Decimal(net))

    def gross(self) -> int:
        """The gross total including the tax."""
        return add_tax(self.net())
