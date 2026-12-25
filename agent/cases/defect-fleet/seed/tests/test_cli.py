import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "expenses.py"
HEADER = "Date;Payee;Amount;Currency\n"
EXPORT = HEADER + """\
02.03.2026;REWE Markt;-1.045,20;EUR

09.03.2026;Uber Trip;-23,50;USD
02.04.2026;ALDI Sued;-38,75;EUR
"""


class CliTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        self.write("export.csv", EXPORT)
        self.write("rates.json", "{ \"USD\": 0.92 }")

    def write(self, name, text):
        (self.dir / name).write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        return subprocess.run([ sys.executable, str(SCRIPT), *args ], cwd=self.dir, capture_output=True, text=True)

    def assert_report(self, args, *lines):
        result = self.run_cli(*args)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "\n".join(lines) + "\n", ""))

    def assert_error(self, args, code, pattern):
        result = self.run_cli(*args)
        self.assertEqual((result.returncode, result.stdout), (code, ""))
        self.assertRegex(result.stderr, rf"\Aexpenses: error: [^\n]*{pattern}[^\n]*\n\Z")

    def test_report(self):
        self.assert_report([ "export.csv" ],
            "Expenses 2026-03-02 to 2026-04-02", "groceries  1083.95", "travel  21.62", "TOTAL  1105.57")

    def test_month(self):
        self.assert_report([ "export.csv", "--month", "2026-04" ],
            "Expenses 2026-04", "groceries  38.75", "TOTAL  38.75")
        self.assert_report([ "export.csv", "--month", "2026-05" ], "no expenses")

    def test_budget(self):
        self.write("budget.json", "{ \"groceries\": 1000, \"travel\": 21.62 }")
        self.assert_report([ "export.csv", "--budget", "budget.json" ],
            "Expenses 2026-03-02 to 2026-04-02", "groceries  1083.95  OVER by 83.95", "travel  21.62", "TOTAL  1105.57")

    def test_usage_errors(self):
        self.write("broken.json", "{")
        (self.dir / "latin1.csv").write_bytes(b"\xfc")
        for args, pattern in (
            ([], "export.csv"),
            ([ "export.csv", "--foo" ], "--foo"),
            ([ "export.csv", "--mon", "2026-04" ], "--mon"),
            ([ "export.csv", "--month", "2026-13" ], "2026-13"),
            ([ "missing.csv" ], "missing.csv"),
            ([ "latin1.csv" ], "latin1.csv"),
            ([ "." ], "cannot read"),
            ([ "export.csv", "--budget", "missing.json" ], "missing.json"),
            ([ "export.csv", "--budget", "broken.json" ], "broken.json")
        ):
            with self.subTest(args):
                self.assert_error(args, 2, pattern)

    def test_data_errors(self):
        for row in ( "31.02.2026;REWE;-1,00;EUR", "01.02.2026;REWE;-1.00;EUR", "01.02.2026;REWE;-1,00;CHF", "01.02.2026;REWE;-1,00" ):
            with self.subTest(row):
                self.write("bad.csv", HEADER + "01.02.2026;REWE;-1,00;EUR\n\n" + row + "\n")
                self.assert_error([ "bad.csv" ], 3, r"line 4\b")

    def test_rates(self):
        (self.dir / "rates.json").unlink()
        self.assert_error([ "export.csv" ], 3, r"line 4\b.*USD")
        self.write("eur.csv", HEADER + "01.02.2026;REWE;-1,00;EUR\n")
        self.assert_report([ "eur.csv" ], "Expenses 2026-02-01 to 2026-02-01", "groceries  1.00", "TOTAL  1.00")
        self.write("rates.json", "[]")
        self.assert_error([ "eur.csv" ], 2, "rates.json")


if __name__ == "__main__":
    unittest.main()
