"""Parsing of the rows, dates, and amounts of the export."""

import re
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import NamedTuple


class Transaction(NamedTuple):
    """A single row of the export."""

    date: date
    payee: str
    amount: Decimal
    currency: str


def parse_date(text: str) -> date:
    """Parse a German date "DD.MM.YYYY"."""
    match = re.fullmatch(r"([0-9]{2})\.([0-9]{2})\.([0-9]{4})", text)
    if match is None:
        raise ValueError(f"invalid date \"{text}\"")
    day, month, year = map(int, match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        raise ValueError(f"invalid date \"{text}\"") from None


def parse_amount(text: str) -> Decimal:
    """Parse a German amount like "-1.234,56"."""
    if re.fullmatch(r"[+-]?([0-9]{1,3}(\.[0-9]{3})+|[0-9]+)(,[0-9]+)?", text) is None:
        raise ValueError(f"invalid amount \"{text}\"")
    return Decimal(text.replace(".", "").replace(",", "."))


def parse_row(row: str) -> Transaction:
    """Parse a single row of the export."""
    fields = [ field.strip() for field in row.split(";") ]
    if len(fields) != 4:
        raise ValueError(f"expected 4 fields, got {len(fields)}")
    return Transaction(parse_date(fields[0]), fields[1], parse_amount(fields[2]), fields[3])


def split_rows(text: str) -> Iterator[tuple[int, str]]:
    """Yield the line number and text of each row, without the header and blank lines."""
    for number, row in enumerate(text.split("\n"), start=1):
        if number > 1 and row.strip() != "":
            yield number, row
