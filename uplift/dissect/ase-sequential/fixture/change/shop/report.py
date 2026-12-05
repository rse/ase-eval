"""The receipt rendering."""

from decimal import Decimal

from .cart import Cart
from .pricing import GIFT_WRAP_CENTS
from .pricing import round_half_up


def money(cents: int) -> str:
    """Render cents as a decimal amount."""
    return f"{cents / 100:.2f}"


def receipt(cart: Cart) -> str:
    """Render the receipt of a cart."""
    out = []
    for name, quantity, unit in cart.lines:
        out.append(f"{quantity} x {name}: {money(quantity * unit)}")
    out.append(f"Net: {money(cart.net())}")
    wrap = GIFT_WRAP_CENTS if cart.gift_wrap else 0
    if cart.gift_wrap:
        out.append(f"Gift wrap: {money(wrap)}")
    out.append(f"Tax: {money(round_half_up(Decimal(cart.gross() - cart.net() - wrap)))}")
    out.append(f"Total: {money(cart.gross())}")
    return "\n".join(out)
