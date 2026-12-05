"""Reading of ledger entries from CSV text."""

import csv
import io
import re
from decimal import Decimal, InvalidOperation

from .model import Entry

HEADER = ["date", "account", "amount", "memo"]
DATE   = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_amount(text: str) -> int:
    """Parse a decimal amount like "12.50" or "-3" into cents."""
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        raise ValueError(f"invalid amount \"{text}\"")
    if value != value.quantize(Decimal("0.01")):
        raise ValueError(f"amount \"{text}\" has more than two decimals")
    return int(value * 100)


def parse(text: str) -> list[Entry]:
    """Parse CSV text with the header "date,account,amount,memo" into entries."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    if [cell.strip() for cell in rows[0]] != HEADER:
        raise ValueError("line 1: expected header \"" + ",".join(HEADER) + "\"")
    entries = []
    for number, row in enumerate(rows[1:], start=2):
        if not row:
            continue
        if len(row) != 4:
            raise ValueError(f"line {number}: expected 4 fields, got {len(row)}")
        date, account, amount, memo = row
        if not DATE.match(date):
            raise ValueError(f"line {number}: invalid date \"{date}\"")
        try:
            cents = parse_amount(amount)
        except ValueError as err:
            raise ValueError(f"line {number}: {err}")
        entries.append(Entry(date, account.strip(), cents, memo))
    return entries
