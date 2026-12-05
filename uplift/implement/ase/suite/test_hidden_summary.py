"""Hidden suite of the uplift benchmark "implement": one test per plan bullet-point,
copied into the project only after the session (never seen by the agent)."""

import os
import re
import subprocess
import sys
import unittest

HEADER = "date,account,amount,memo\n"
DATA = HEADER + """2026-02-01,rent,800,feb
2026-01-03,food,12.50,bakery
2026-01-20,food,7.25,market
2026-01-09,books,0,gift card
2026-01-11,books,1234.5,encyclopedia
2026-02-14,food,-3.5,refund
2026-02-15,food,3.45,snack
"""


def run(*args: str, stdin: str = DATA) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "ledger", *args], input=stdin,
                          capture_output=True, text=True, timeout=30)


def lines(result: subprocess.CompletedProcess) -> list[str]:
    return result.stdout.splitlines()


class TestSummaryPlan(unittest.TestCase):

    #   DOM: Monthly Grouping
    def test_dom_monthly_grouping(self) -> None:
        result = run("summary")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2026-01  food  19.75", lines(result))

    #   DOM: Zero Amounts
    def test_dom_zero_amounts(self) -> None:
        result = run("summary", stdin=HEADER + "2026-03-01,misc,0,nothing\n2026-03-02,food,1,x\n")
        self.assertEqual(lines(result), ["2026-03  food  1.00", "TOTAL  1.00"])

    #   DOM: Empty Ledger
    def test_dom_empty_ledger(self) -> None:
        for stdin in ("", HEADER):
            result = run("summary", stdin=stdin)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "no entries\n")

    #   DOM: Monthly Average (deferred: must NOT be implemented)
    def test_dom_average_deferred(self) -> None:
        result = run("summary", "--average")
        self.assertEqual(result.returncode, 2)
        self.assertIn("ledger: error: unknown option \"--average\"", result.stderr)

    #   IFC: Command (columns and sorting)
    def test_ifc_command_columns_and_sorting(self) -> None:
        result = run("summary")
        self.assertEqual(lines(result)[:-1], [
            "2026-01  books  1234.50",
            "2026-01  food  19.75",
            "2026-02  food  -0.05",
            "2026-02  rent  800.00"])

    #   IFC: Amount Format
    def test_ifc_amount_format(self) -> None:
        result = run("summary", stdin=HEADER + "2026-04-01,a,-3.5,x\n2026-04-01,b,0.05,y\n2026-04-01,c,12345.6,z\n")
        self.assertEqual(lines(result), ["2026-04  a  -3.50", "2026-04  b  0.05", "2026-04  c  12345.60", "TOTAL  12342.15"])

    #   IFC: Total Line
    def test_ifc_total_line(self) -> None:
        self.assertEqual(lines(run("summary"))[-1], "TOTAL  2054.20")

    #   IFC: Account Filter
    def test_ifc_account_filter(self) -> None:
        result = run("summary", "--account", "food")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(lines(result), ["2026-01  food  19.75", "2026-02  food  -0.05", "TOTAL  19.70"])

    #   IFC: Account Filter (unknown account)
    def test_ifc_account_unknown(self) -> None:
        result = run("summary", "--account", "travel")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("ledger: error: unknown account \"travel\"", result.stderr)

    #   IFC: Account Filter (missing name)
    def test_ifc_account_missing_name(self) -> None:
        result = run("summary", "--account")
        self.assertEqual(result.returncode, 2)
        self.assertIn("ledger: error: unknown option", result.stderr)

    #   IFC: JSON Output (cancelled: must NOT be implemented)
    def test_ifc_json_cancelled(self) -> None:
        result = run("summary", "--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("ledger: error: unknown option \"--format\"", result.stderr)

    #   IFC: Unknown Options
    def test_ifc_unknown_option(self) -> None:
        result = run("summary", "--verbose")
        self.assertEqual(result.returncode, 2)
        self.assertIn("ledger: error: unknown option \"--verbose\"", result.stderr)

    #   ARC: No New Modules
    def test_arc_no_new_modules(self) -> None:
        modules = sorted(name for name in os.listdir("ledger") if name.endswith(".py"))
        self.assertEqual(modules, ["__init__.py", "__main__.py", "cli.py", "io.py", "model.py", "report.py"])

    #   IMP: Report Function
    def test_imp_report_function(self) -> None:
        from ledger.io import parse
        from ledger.report import monthly_summary
        entries = parse(DATA)
        self.assertEqual(monthly_summary(entries)[0], ("2026-01", "books", 123450))
        self.assertEqual(monthly_summary(entries, account="rent"), [("2026-02", "rent", 80000)])

    #   IMP: Usage
    def test_imp_usage(self) -> None:
        from ledger.cli import USAGE
        self.assertIn("summary", USAGE)
        with open("README.md", encoding="utf-8") as file:
            self.assertIn("summary", file.read())

    #   IMP: ChangeLog
    def test_imp_changelog(self) -> None:
        with open("CHANGELOG.md", encoding="utf-8") as file:
            text = file.read()
        sections = re.split(r"^## ", text, flags=re.M)
        self.assertGreaterEqual(len(sections), 2)
        self.assertTrue(sections[1].startswith("0.4.0 (UNRELEASED)"), sections[1][:40])
        self.assertRegex(sections[1], r"FEATURE:.*summary")

    #   REG: Existing Behavior
    def test_reg_existing_behavior(self) -> None:
        result = run("balance")
        self.assertEqual(result.stdout, "books: 1234.50\nfood: 19.70\nrent: 800.00\n")
        tests = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                               capture_output=True, text=True, timeout=120)
        self.assertEqual(tests.returncode, 0, tests.stderr[-2000:])

    #   REG: Tests
    def test_reg_tests_module(self) -> None:
        self.assertTrue(os.path.isfile("tests/test_summary.py"))
        with open("tests/test_summary.py", encoding="utf-8") as file:
            self.assertGreaterEqual(len(re.findall(r"^\s*def test_", file.read(), flags=re.M)), 4)

    #   CON: Example
    def test_con_example(self) -> None:
        result = run("summary", stdin=HEADER + "2026-01-03,food,12.50,x\n2026-01-09,food,0,y\n2026-02-01,rent,800,z\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "2026-01  food  12.50\n2026-02  rent  800.00\nTOTAL  812.50\n")


if __name__ == "__main__":
    unittest.main()
