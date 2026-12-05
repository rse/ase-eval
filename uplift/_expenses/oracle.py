"""Reference implementation of the hidden specification of the uplift benchmarks
"elicit", "handoff" (never copied into a sandbox except as the hidden oracle)."""

import csv
import json
import os
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CATEGORIES = [
    ("groceries",     ("REWE", "EDEKA", "ALDI")),
    ("travel",        ("BAHN", "UBER", "LUFTHANSA")),
    ("subscriptions", ("NETFLIX", "SPOTIFY")),
]


class UsageError(Exception):
    pass


class DataError(Exception):
    pass


def category(payee: str) -> str:
    upper = payee.upper()
    for name, patterns in CATEGORIES:
        if any(pattern in upper for pattern in patterns):
            return name
    return "other"


def parse_amount(text: str, line: int) -> Decimal:
    raw = text.strip().replace(".", "").replace(",", ".")
    try:
        return Decimal(raw)
    except InvalidOperation:
        raise DataError(f"line {line}: invalid amount \"{text}\"")


def parse_date(text: str, line: int) -> str:
    parts = text.strip().split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts) or len(parts[2]) != 4:
        raise DataError(f"line {line}: invalid date \"{text}\"")
    day, month, year = (int(part) for part in parts)
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise DataError(f"line {line}: invalid date \"{text}\"")
    return f"{year:04d}-{month:02d}-{day:02d}"


def cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def main(argv: list[str]) -> int:
    try:
        path, month, budget_file = None, None, None
        args = list(argv)
        while args:
            arg = args.pop(0)
            if arg == "--month" and args:
                month = args.pop(0)
            elif arg == "--budget" and args:
                budget_file = args.pop(0)
            elif arg.startswith("-"):
                raise UsageError(f"unknown option \"{arg}\"")
            elif path is None:
                path = arg
            else:
                raise UsageError(f"unexpected argument \"{arg}\"")
        if path is None:
            raise UsageError("missing export file")
        try:
            with open(path, encoding="utf-8") as file:
                rows = list(csv.reader(file, delimiter=";"))
        except OSError:
            raise UsageError(f"cannot read \"{path}\"")
        try:
            with open("rates.json", encoding="utf-8") as file:
                rates = {key: Decimal(str(value)) for key, value in json.load(file).items()}
        except OSError:
            rates = {}
        rates["EUR"] = Decimal("1")
        budget = {}
        if budget_file is not None:
            try:
                with open(budget_file, encoding="utf-8") as file:
                    budget = {key: Decimal(str(value)) for key, value in json.load(file).items()}
            except OSError:
                raise UsageError(f"cannot read \"{budget_file}\"")

        seen, spend, dates = set(), {}, []
        for line, row in enumerate(rows[1:], start=2):
            if not row or all(cell.strip() == "" for cell in row):
                continue
            if len(row) != 4:
                raise DataError(f"line {line}: expected 4 fields")
            date = parse_date(row[0], line)
            payee = row[1].strip()
            amount = parse_amount(row[2], line)
            currency = row[3].strip().upper()
            if currency not in rates:
                raise DataError(f"line {line}: unknown currency \"{currency}\"")
            if month is not None and date[:7] != month:
                continue
            key = (date, payee.upper(), amount, currency)
            if key in seen:
                continue
            seen.add(key)
            eur = cents(amount * rates[currency])
            name = category(payee)
            if eur > 0 and name == "other":
                continue
            spend[name] = spend.get(name, Decimal("0")) - eur
            dates.append(date)

        lines = [(name, value) for name, value in spend.items() if value != 0]
        if not lines:
            print("no expenses")
            return 0
        lines.sort(key=lambda item: (-item[1], item[0]))
        print(f"Expenses {month}" if month is not None else f"Expenses {min(dates)} to {max(dates)}")
        for name, value in lines:
            text = f"{name}  {value:.2f}"
            if name in budget and value > budget[name]:
                text += f"  OVER by {value - budget[name]:.2f}"
            print(text)
        print(f"TOTAL  {sum(value for _, value in lines):.2f}")
        return 0
    except UsageError as err:
        print(f"expenses: error: {err}", file=sys.stderr)
        return 2
    except DataError as err:
        print(f"expenses: error: {err}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
