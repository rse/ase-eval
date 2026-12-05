"""The receipt rendering."""

from decimal import Decimal

from .cart import Cart
from .pricing import _round_cents


def money(cents: int) -> str:
    """Render cents as a decimal amount."""
    return f"{cents / 100:.2f}"


def receipt(cart: Cart) -> str:
    """Render the receipt of a cart."""
    out = []
    for name, quantity, unit in cart.lines:
        out.append(f"{quantity} x {name}: {money(quantity * unit)}")
    out.append(f"Net: {money(cart.net())}")
    out.append(f"Tax: {money(_round_cents(Decimal(cart.gross() - cart.net())))}")
    out.append(f"Total: {money(cart.gross())}")
    return "\n".join(out)
