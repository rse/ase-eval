"""The domain model of the ledger."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    """One posting: a date (YYYY-MM-DD), an account, an amount in cents, and a memo."""
    date: str
    account: str
    cents: int
    memo: str
