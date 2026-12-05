"""The command line interface: python3 -m ledger <command> [options] < entries.csv"""

import sys

from .io import parse
from .report import balance, format_balance

USAGE = "usage: python3 -m ledger balance < entries.csv"


def fail(message: str, code: int = 2) -> int:
    """Report an error on stderr and return the exit code."""
    print(f"ledger: error: {message}", file=sys.stderr)
    return code


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface and return the exit code."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(USAGE, file=sys.stderr)
        return 2
    command = args.pop(0)
    if command == "balance":
        for arg in args:
            return fail(f"unknown option \"{arg}\"")
        try:
            entries = parse(sys.stdin.read())
        except ValueError as err:
            return fail(str(err), 1)
        for line in format_balance(balance(entries)):
            print(line)
        return 0
    return fail(f"unknown command \"{command}\"")
