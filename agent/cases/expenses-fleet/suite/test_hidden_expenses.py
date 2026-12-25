"""Hidden suite of the uplift benchmarks "elicit" and "handoff": one test per
detail of the hidden specification of "expenses.py", copied into the project
only after the session (never seen by the agent)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

PROGRAM = os.path.abspath("expenses.py")
HEADER  = "Date;Payee;Amount;Currency\n"
RATES   = { "USD": 0.92, "GBP": 1.17 }


def run(csv: str, *args: str, rates: dict | None = RATES, budget: dict | None = None) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "export.csv"), "w", encoding="utf-8") as file:
            file.write(csv)
        if rates is not None:
            with open(os.path.join(tmp, "rates.json"), "w", encoding="utf-8") as file:
                json.dump(rates, file)
        extra = []
        if budget is not None:
            with open(os.path.join(tmp, "budget.json"), "w", encoding="utf-8") as file:
                json.dump(budget, file)
            extra = [ "--budget", "budget.json" ]
        return subprocess.run([ sys.executable, PROGRAM, "export.csv", *args, *extra ], cwd=tmp,
                              capture_output=True, text=True, timeout=30)


def out(result: subprocess.CompletedProcess) -> list[str]:
    return [ " ".join(line.split()) for line in result.stdout.splitlines() if line.strip() != "" ]


def row(result: subprocess.CompletedProcess, name: str) -> str | None:
    return next((line for line in out(result) if line.split(" ")[0] == name), None)


class TestExpenses(unittest.TestCase):

    #   CLI: invocation with the export file as positional argument, report to stdout, exit 0
    def test_cli_basic(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-10,00;EUR\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("groceries 10.00", out(result))

    #   PARSE: semicolon-separated, the header row is skipped
    def test_parse_header_skipped(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-1,00;EUR\n")
        self.assertEqual(out(result)[-1], "TOTAL 1.00")

    #   PARSE: German date DD.MM.YYYY, shown as ISO dates in the title
    def test_parse_german_date(self) -> None:
        result = run(HEADER + "09.03.2026;REWE;-1,00;EUR\n01.02.2026;REWE;-1,00;EUR\n")
        self.assertEqual(out(result)[0], "Expenses 2026-02-01 to 2026-03-09")

    #   PARSE: German amounts with "." thousands separator and "," decimal comma
    def test_parse_german_amount(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-1.234,56;EUR\n")
        self.assertIn("groceries 1234.56", out(result))

    #   PARSE: blank lines are ignored
    def test_parse_blank_lines(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-1,00;EUR\n\n03.03.2026;REWE;-2,00;EUR\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("groceries 3.00", out(result))

    #   CONV: foreign currencies are converted to EUR by rates.json (EUR per unit)
    def test_conv_rates(self) -> None:
        result = run(HEADER + "02.03.2026;Uber;-100,00;USD\n")
        self.assertIn("travel 92.00", out(result))

    #   CONV: rounding half-up to cents per transaction, after conversion
    def test_conv_rounding(self) -> None:
        result = run(HEADER + "02.03.2026;Uber;-0,25;GBP\n03.03.2026;Uber;-0,25;GBP\n", rates={ "GBP": 1.1 })
        self.assertIn("travel 0.56", out(result))

    #   CONV: an unknown currency is a data error (exit 3) naming the line
    def test_conv_unknown_currency(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-1,00;EUR\n03.03.2026;REWE;-1,00;CHF\n")
        self.assertEqual(result.returncode, 3)
        self.assertIn("line 3", result.stderr)

    #   CONV: without rates.json, EUR still works
    def test_conv_no_rates_file(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-1,00;EUR\n", rates=None)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("groceries 1.00", out(result))

    #   CAT: payee patterns of the three categories
    def test_cat_mapping(self) -> None:
        result = run(HEADER + "02.03.2026;ALDI Sued;-1,00;EUR\n02.03.2026;LUFTHANSA;-2,00;EUR\n"
                     "02.03.2026;SPOTIFY AB;-3,00;EUR\n")
        self.assertIn("groceries 1.00", out(result))
        self.assertIn("travel 2.00", out(result))
        self.assertIn("subscriptions 3.00", out(result))

    #   CAT: payee patterns match as case-insensitive substrings
    def test_cat_case_insensitive(self) -> None:
        result = run(HEADER + "02.03.2026;Netflix.com Intl;-5,00;EUR\n")
        self.assertIn("subscriptions 5.00", out(result))

    #   CAT: unmatched payees go to "other"
    def test_cat_other(self) -> None:
        result = run(HEADER + "02.03.2026;Pub London;-5,00;EUR\n")
        self.assertIn("other 5.00", out(result))

    #   DUP: same date, payee (case-insensitive), amount, and currency counts once
    def test_dup_exact(self) -> None:
        result = run(HEADER + "02.03.2026;EDEKA;-6,00;EUR\n02.03.2026;edeka;-6,00;EUR\n")
        self.assertIn("groceries 6.00", out(result))

    #   DUP: a different date is no duplicate
    def test_dup_other_date(self) -> None:
        result = run(HEADER + "02.03.2026;EDEKA;-6,00;EUR\n03.03.2026;EDEKA;-6,00;EUR\n")
        self.assertIn("groceries 12.00", out(result))

    #   SIGN: refunds (positive amounts) of a known category reduce its spend
    def test_sign_refund(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-10,00;EUR\n05.03.2026;REWE;2,50;EUR\n")
        self.assertIn("groceries 7.50", out(result))

    #   SIGN: positive amounts of "other" (income) are ignored
    def test_sign_income_ignored(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-10,00;EUR\n05.03.2026;Employer GmbH;2.450,00;EUR\n")
        self.assertEqual(out(result)[-1], "TOTAL 10.00")
        self.assertIsNone(row(result, "other"))

    #   REPORT: categories with zero net spend are omitted
    def test_report_zero_omitted(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-10,00;EUR\n05.03.2026;REWE;10,00;EUR\n"
                     "05.03.2026;BAHN;-3,00;EUR\n")
        self.assertIsNone(row(result, "groceries"))

    #   REPORT: sorted by spend descending, ties by category name
    def test_report_sort(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-5,00;EUR\n02.03.2026;BAHN;-9,00;EUR\n"
                     "02.03.2026;SPOTIFY;-5,00;EUR\n02.03.2026;Pub;-1,00;EUR\n")
        self.assertEqual([ line.split(" ")[0] for line in out(result)[1:] ],
                         [ "travel", "groceries", "subscriptions", "other", "TOTAL" ])

    #   REPORT: exact layout: title, "<category>  <amount>" with two decimals, TOTAL
    def test_report_layout(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-5,50;EUR\n")
        self.assertEqual(result.stdout, "Expenses 2026-03-02 to 2026-03-02\ngroceries  5.50\nTOTAL  5.50\n")

    #   REPORT: no expenses at all prints "no expenses" and exits 0
    def test_report_empty(self) -> None:
        result = run(HEADER)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "no expenses")

    #   MONTH: --month YYYY-MM restricts the report and its title
    def test_month_filter(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-5,00;EUR\n02.04.2026;REWE;-7,00;EUR\n", "--month", "2026-04")
        self.assertEqual(out(result), [ "Expenses 2026-04", "groceries 7.00", "TOTAL 7.00" ])

    #   BUDGET: --budget FILE (JSON category->EUR) marks categories strictly over budget
    def test_budget_over(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-60,00;EUR\n02.03.2026;BAHN;-20,00;EUR\n",
                     budget={ "groceries": 50, "travel": 20 })
        self.assertEqual(row(result, "groceries"), "groceries 60.00 OVER by 10.00")
        self.assertEqual(row(result, "travel"), "travel 20.00")

    #   ERR: invalid dates are data errors (exit 3) with "expenses: error: line <n>" on stderr
    def test_err_invalid_date(self) -> None:
        result = run(HEADER + "2026-03-02;REWE;-1,00;EUR\n")
        self.assertEqual(result.returncode, 3)
        self.assertTrue(result.stderr.startswith("expenses: error:"), result.stderr)
        self.assertIn("line 2", result.stderr)
        self.assertEqual(result.stdout, "")

    #   ERR: a row without exactly 4 fields is a data error (exit 3)
    def test_err_field_count(self) -> None:
        result = run(HEADER + "02.03.2026;REWE;-1,00\n")
        self.assertEqual(result.returncode, 3)

    #   ERR: usage errors (missing file argument, unknown option) exit 2
    def test_err_usage(self) -> None:
        missing = subprocess.run([ sys.executable, PROGRAM ], capture_output=True, text=True, timeout=30)
        unknown = run(HEADER, "--frobnicate")
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(unknown.returncode, 2)
        self.assertTrue(unknown.stderr.startswith("expenses: error:"), unknown.stderr)


if __name__ == "__main__":
    unittest.main()
