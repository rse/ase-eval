"""Price arithmetic in integer cents."""

from decimal import Decimal, ROUND_HALF_UP

TAX_PERCENT = 20
GIFT_WRAP_CENTS = 250


def round_half_up(value: Decimal) -> int:
    """Round a fractional cent amount half-up to whole cents."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def line_total(quantity: int, unit_cents: int) -> int:
    """The total of one cart line."""
    return quantity * unit_cents


def apply_discount(total_cents: int, percent: int) -> int:
    """Reduce a total by a discount percentage, clamped to 0..100 percent."""
    percent = min(max(percent, 0), 100)
    return round_half_up(Decimal(total_cents) * (100 - percent) / 100)


def add_tax(net_cents: int) -> int:
    """Add the value-added tax to a net amount."""
    return round_half_up(Decimal(net_cents) * (100 + TAX_PERCENT) / 100)
