"""Price arithmetic in integer cents."""

from decimal import Decimal, ROUND_HALF_UP

TAX_PERCENT = 20


def _round_cents(value: Decimal) -> int:
    """Round a fractional cent amount half-up to whole cents."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def line_total(quantity: int, unit_cents: int) -> int:
    """The total of one cart line."""
    return quantity * unit_cents


def apply_discount(total_cents: int, percent: int) -> int:
    """Reduce a total by a discount percentage."""
    return _round_cents(Decimal(total_cents) * (100 - percent) / 100)


def add_tax(net_cents: int) -> int:
    """Add the value-added tax to a net amount."""
    return _round_cents(Decimal(net_cents) * (100 + TAX_PERCENT) / 100)
