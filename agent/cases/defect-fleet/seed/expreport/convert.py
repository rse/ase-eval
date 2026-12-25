"""Exchange rates, conversion to EUR, and rounding."""

import json
from decimal import ROUND_HALF_UP, Decimal


def parse_numbers(text: str) -> dict[str, Decimal]:
    """Parse a JSON object mapping names to numbers, without any use of float."""
    data = json.loads(text, parse_float=Decimal, parse_int=Decimal, parse_constant=str)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    for name, value in data.items():
        if not isinstance(value, Decimal):
            raise ValueError(f"expected a number for \"{name}\"")
    return data


def round_cents(amount: Decimal) -> Decimal:
    """Round an amount half-up to cents."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def to_eur(amount: Decimal, currency: str, rates: dict[str, Decimal]) -> Decimal:
    """Convert an amount to EUR, rounded to cents."""
    if currency != "EUR" and currency not in rates:
        raise ValueError(f"unknown currency \"{currency}\"")
    rate = Decimal(1) if currency == "EUR" else rates[currency]
    try:
        return round_cents(amount * rate)
    except ArithmeticError:
        raise ValueError("invalid amount (out of range)") from None
