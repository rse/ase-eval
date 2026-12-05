"""The shopping cart."""

from dataclasses import dataclass, field
from decimal import Decimal

from .pricing import GIFT_WRAP_CENTS
from .pricing import add_tax, apply_discount, line_total, round_half_up


@dataclass
class Cart:
    """A cart of (name, quantity, unit price in cents) lines, a discount percentage, and a gift wrap flag."""
    lines: list[tuple[str, int, int]] = field(default_factory=list)
    discount: int = 0
    gift_wrap: bool = False

    def add(self, name: str, quantity: int, unit_cents: int) -> None:
        """Add a line to the cart."""
        self.lines.append((name, quantity, unit_cents))

    def net(self) -> int:
        """The net total after the discount."""
        subtotal = sum(line_total(quantity, unit) for _, quantity, unit in self.lines)
        net = apply_discount(subtotal, self.discount)
        return round_half_up(Decimal(net))

    def gross(self) -> int:
        """The gross total including the tax (and the taxed gift wrap fee)."""
        return add_tax(self.net() + (GIFT_WRAP_CENTS if self.gift_wrap else 0))
