import unittest
from decimal import Decimal

from expreport.parse import parse_row
from expreport.report import build_report


def report(*rows, **options):
    transactions = [ parse_row(row) for row in rows ]
    return build_report([ (transaction, transaction.amount) for transaction in transactions ], **options).split("\n")


class ReportTest(unittest.TestCase):
    def test_duplicates(self):
        self.assertEqual(report(
            "01.03.2026;REWE;-10,00;EUR", "01.03.2026;Pub;-1,00;EUR", "01.03.2026;REWE;-10,0;EUR",
            "02.03.2026;REWE;-10,00;EUR", "01.03.2026;REWE;-10,00;USD", "01.03.2026;REWE;-10,01;EUR"
        ), [ "Expenses 2026-03-01 to 2026-03-02", "groceries  40.01", "other  1.00", "TOTAL  41.01" ])

    def test_refunds(self):
        self.assertEqual(report("01.03.2026;REWE;-10,00;EUR", "05.03.2026;REWE;2,50;EUR"),
            [ "Expenses 2026-03-01 to 2026-03-05", "groceries  7.50", "TOTAL  7.50" ])

    def test_refund_exceeding_spend(self):
        self.assertEqual(report("01.03.2026;Pub;-10,00;EUR", "05.03.2026;REWE;2,50;EUR"),
            [ "Expenses 2026-03-01 to 2026-03-05", "other  10.00", "groceries  -2.50", "TOTAL  7.50" ])

    def test_income(self):
        self.assertEqual(report("01.01.2026;Employer;2.000,00;EUR", "01.03.2026;Pub;-10,00;EUR"),
            [ "Expenses 2026-03-01 to 2026-03-01", "other  10.00", "TOTAL  10.00" ])

    def test_sorting(self):
        self.assertEqual(report(
            "09.03.2026;Uber;-5,00;EUR", "01.03.2026;REWE;-5,00;EUR",
            "03.03.2026;Pub;-100,00;EUR", "04.03.2026;Netflix;-20,00;EUR"
        ), [ "Expenses 2026-03-01 to 2026-03-09", "other  100.00", "subscriptions  20.00",
             "groceries  5.00", "travel  5.00", "TOTAL  130.00" ])

    def test_zero_categories(self):
        self.assertEqual(report("01.03.2026;REWE;-5,00;EUR", "02.03.2026;REWE;5,00;EUR", "03.03.2026;Pub;-1,00;EUR"),
            [ "Expenses 2026-03-01 to 2026-03-03", "other  1.00", "TOTAL  1.00" ])

    def test_no_expenses(self):
        self.assertEqual(report(), [ "no expenses" ])
        self.assertEqual(report("01.03.2026;Employer;1,00;EUR", "01.03.2026;REWE;1,00;EUR"), [ "no expenses" ])

    def test_budget(self):
        rows = ( "01.03.2026;REWE;-10,00;EUR", "01.03.2026;Uber;-10,00;EUR" )
        self.assertEqual(report(*rows, budget={ "groceries": Decimal("10"), "travel": Decimal("9.99") })[1:3],
            [ "groceries  10.00", "travel  10.00  OVER by 0.01" ])


if __name__ == "__main__":
    unittest.main()
