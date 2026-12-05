"""Reports over ledger entries."""

from .model import Entry


def format_cents(cents: int) -> str:
    """Format cents as a decimal amount with two decimals, e.g. -350 as "-3.50"."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


def balance(entries: list[Entry]) -> dict[str, int]:
    """Sum the amounts per account."""
    result: dict[str, int] = {}
    for entry in entries:
        result[entry.account] = result.get(entry.account, 0) + entry.cents
    return result


def format_balance(totals: dict[str, int]) -> list[str]:
    """Render the balance as one "<account>: <amount>" line per account, sorted by account."""
    return [f"{account}: {format_cents(totals[account])}" for account in sorted(totals)]
