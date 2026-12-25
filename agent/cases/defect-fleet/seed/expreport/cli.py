"""Command-line interface: options, errors, and exit codes."""

import argparse
import re
import sys
from decimal import Decimal
from typing import NoReturn

from expreport.convert import parse_numbers, to_eur
from expreport.parse import parse_row, split_rows
from expreport.report import build_report


class UsageError(Exception):
    """Wrong usage or unreadable file (exit code 2)."""


class DataError(Exception):
    """Invalid data in the export (exit code 3)."""


class Parser(argparse.ArgumentParser):
    """Argument parser reporting its errors as a UsageError."""

    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def read_file(path: str) -> str:
    """Read a text file."""
    try:
        with open(path, encoding="utf-8-sig") as file:
            return file.read()
    except OSError as err:
        raise UsageError(f"cannot read \"{path}\": {err.strerror}") from err
    except UnicodeDecodeError as err:
        raise UsageError(f"cannot read \"{path}\": not UTF-8 encoded") from err


def read_numbers(path: str) -> dict[str, Decimal]:
    """Read a JSON file mapping names to numbers."""
    text = read_file(path)
    try:
        return parse_numbers(text)
    except ValueError as err:
        raise UsageError(f"cannot read \"{path}\": {err}") from err


def read_rates() -> dict[str, Decimal]:
    """Read the optional exchange rates of the current directory."""
    try:
        return read_numbers("rates.json")
    except UsageError as err:
        if isinstance(err.__cause__, FileNotFoundError):
            return {}
        raise


def run(args: list[str]) -> str:
    """Create the report for the command-line arguments."""
    parser = Parser(prog="expenses.py", description="Expense report of a bank account export.", allow_abbrev=False)
    parser.add_argument("export", metavar="export.csv", help="bank account export")
    parser.add_argument("--month", metavar="YYYY-MM", help="count only the transactions of this month")
    parser.add_argument("--budget", metavar="budget.json", help="EUR limits per category")
    opts = parser.parse_args(args)
    if opts.month is not None and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", opts.month) is None:
        raise UsageError(f"invalid month \"{opts.month}\" (expected YYYY-MM)")

    text    = read_file(opts.export)
    budget  = read_numbers(opts.budget) if opts.budget is not None else None
    rates   = read_rates()
    entries = []
    for number, row in split_rows(text):
        try:
            transaction = parse_row(row)
            entries.append((transaction, to_eur(transaction.amount, transaction.currency, rates)))
        except ValueError as err:
            raise DataError(f"line {number}: {err}") from err
    return build_report(entries, opts.month, budget)


def main() -> None:
    """Print the report, or exit with an error."""
    try:
        print(run(sys.argv[1:]))
    except (UsageError, DataError) as err:
        # keep the error on a single line, whatever the input contains
        print("expenses: error:", " ".join(str(err).split()), file=sys.stderr)
        sys.exit(2 if isinstance(err, UsageError) else 3)
