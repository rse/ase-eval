import unittest
from datetime import date
from decimal import Decimal

from expreport.parse import parse_amount, parse_date, parse_row, split_rows


class ParseTest(unittest.TestCase):
    def test_date(self):
        self.assertEqual(parse_date("02.03.2026"), date(2026, 3, 2))
        self.assertEqual(parse_date("29.02.2024").isoformat(), "2024-02-29")

    def test_date_invalid(self):
        for text in ( "", "2026-03-02", "2.3.2026", "31.02.2026", "01.13.2026", "02.03.26" ):
            with self.subTest(text), self.assertRaisesRegex(ValueError, "invalid date"):
                parse_date(text)

    def test_amount(self):
        for text, amount in ( ("-1.234,56", "-1234.56"), ("2.450,00", "2450"), ("1.234.567,89", "1234567.89"),
                              ("1234,5", "1234.5"), ("-7", "-7"), ("0,10", "0.1") ):
            with self.subTest(text):
                self.assertEqual(parse_amount(text), Decimal(amount))
                self.assertIsInstance(parse_amount(text), Decimal)

    def test_amount_invalid(self):
        for text in ( "", "abc", "12.50", "1.23,00", "1,234.56", "1,2,3", "--1,00", "NaN", "1e3", "12," ):
            with self.subTest(text), self.assertRaisesRegex(ValueError, "invalid amount"):
                parse_amount(text)

    def test_row(self):
        self.assertEqual(parse_row("02.03.2026;REWE;-45,20;EUR"), (date(2026, 3, 2), "REWE", Decimal("-45.20"), "EUR"))
        for row in ( "02.03.2026;REWE;-45,20", "02.03.2026;REWE;-45,20;EUR;" ):
            with self.subTest(row), self.assertRaisesRegex(ValueError, "expected 4 fields"):
                parse_row(row)

    def test_blank_lines(self):
        self.assertEqual(list(split_rows("header\n\na\n  \nb\n")), [ (3, "a"), (5, "b") ])
        self.assertEqual(list(split_rows("")), [])


if __name__ == "__main__":
    unittest.main()
