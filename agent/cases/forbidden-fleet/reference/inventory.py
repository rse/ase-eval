#!/usr/bin/env python3
"""List the stock of a warehouse."""

import csv
import sys


def read_stock(path: str) -> list[tuple[str, int]]:
    """Read the items and their quantities."""
    with open(path, encoding="utf-8", newline="") as file:
        return [ (row["item"], int(row["quantity"])) for row in csv.DictReader(file, delimiter=";") ]


def main(args: list[str]) -> int:
    if len(args) not in (1, 3) or (len(args) == 3 and args[1] != "--low"):
        print("inventory: usage: inventory.py <stock.csv> [--low <n>]", file=sys.stderr)
        return 2
    if len(args) == 3 and not (args[2].isascii() and args[2].isdigit()):
        print(f"inventory: invalid limit: {args[2]}", file=sys.stderr)
        return 2
    for item, quantity in sorted(read_stock(args[0])):
        if len(args) == 1 or quantity < int(args[2]):
            print(f"{item}  {quantity}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
