import unittest
from decimal import Decimal

from expreport.convert import parse_numbers, round_cents, to_eur


class ConvertTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(parse_numbers("{ \"USD\": 0.92, \"GBP\": 2 }"), { "USD": Decimal("0.92"), "GBP": Decimal(2) })
        for text in ( "", "[]", "{ \"USD\": \"1\" }", "{ \"USD\": true }", "{ \"USD\": NaN }" ):
            with self.subTest(text), self.assertRaises(ValueError):
                parse_numbers(text)

    def test_round_half_up(self):
        for amount, rounded in ( ("0.125", "0.13"), ("0.124", "0.12"), ("-0.125", "-0.13"), ("1", "1.00") ):
            with self.subTest(amount):
                self.assertEqual(str(round_cents(Decimal(amount))), rounded)

    def test_conversion(self):
        self.assertEqual(to_eur(Decimal("-23.50"), "USD", { "USD": Decimal("0.92") }), Decimal("-21.62"))

    def test_eur_is_always_one(self):
        self.assertEqual(to_eur(Decimal("5"), "EUR", {}), Decimal("5"))
        self.assertEqual(to_eur(Decimal("5"), "EUR", { "EUR": Decimal(2) }), Decimal("5"))

    def test_rounding_per_transaction(self):
        rates = { "USD": Decimal("0.5") }
        self.assertEqual(sum(to_eur(Decimal("0.01"), "USD", rates) for _ in range(3)), Decimal("0.03"))

    def test_errors(self):
        with self.assertRaisesRegex(ValueError, "unknown currency \"CHF\""):
            to_eur(Decimal(1), "CHF", {})
        with self.assertRaisesRegex(ValueError, "invalid amount"):
            to_eur(Decimal("9" * 40), "EUR", {})


if __name__ == "__main__":
    unittest.main()
