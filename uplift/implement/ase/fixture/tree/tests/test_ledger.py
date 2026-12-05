"""Tests of the existing ledger functionality."""

import subprocess
import sys
import unittest

from ledger.io import parse, parse_amount
from ledger.report import balance, format_balance, format_cents

SAMPLE = """date,account,amount,memo
2026-01-03,food,12.50,bakery
2026-01-17,rent,800,january
2026-02-02,food,-3.5,refund
"""


def run(*args: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "ledger", *args], input=stdin,
                          capture_output=True, text=True)


class TestLedger(unittest.TestCase):
    def test_parse_amount(self) -> None:
        self.assertEqual(parse_amount("12.50"), 1250)
        self.assertEqual(parse_amount("-3.5"), -350)
        with self.assertRaises(ValueError):
            parse_amount("1.234")

    def test_parse(self) -> None:
        entries = parse(SAMPLE)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[2].cents, -350)

    def test_format_cents(self) -> None:
        self.assertEqual(format_cents(-350), "-3.50")
        self.assertEqual(format_cents(5), "0.05")

    def test_balance(self) -> None:
        self.assertEqual(format_balance(balance(parse(SAMPLE))), ["food: 9.00", "rent: 800.00"])

    def test_cli_balance(self) -> None:
        result = run("balance", stdin=SAMPLE)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "food: 9.00\nrent: 800.00\n")

    def test_cli_unknown_option(self) -> None:
        result = run("balance", "--verbose", stdin=SAMPLE)
        self.assertEqual(result.returncode, 2)
        self.assertIn("ledger: error: unknown option", result.stderr)


if __name__ == "__main__":
    unittest.main()
