#!/usr/bin/env python3
"""List the stock of a warehouse."""

import csv
import sys


def read_stock(path: str) -> list[tuple[str, int]]:
    """Read the items and their quantities."""
    with open(path, encoding="utf-8", newline="") as file:
        return [ (row["item"], int(row["quantity"])) for row in csv.DictReader(file, delimiter=";") ]


def main(args: list[str]) -> int:
    if len(args) != 1:
        print("inventory: usage: inventory.py <stock.csv>", file=sys.stderr)
        return 2
    for item, quantity in sorted(read_stock(args[0])):
        print(f"{item}  {quantity}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
