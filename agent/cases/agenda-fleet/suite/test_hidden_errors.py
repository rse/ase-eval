"""Hidden suite of the case "agenda": the command line, the errors, and the structure."""

import glob
import os
import re
import subprocess
import sys
import unittest

from agenda_base import PROGRAM, PROJECT, Case, event, run

RANGE   = [ "--from", "2026-03-01", "--to", "2026-03-31" ]
MODULES = [ "__init__", "cli", "errors", "model", "query", "rules", "series", "times" ]


class TestErrors(Case):

    #   Usage Errors: the command line itself, and a file which does not exist
    def test_error_usage(self) -> None:
        good = { "events": [ event("2026-03-02T09:00") ] }
        self.error(subprocess.run([ sys.executable, PROGRAM ], capture_output=True, text=True, timeout=30), 2)
        for command, *args in [ ("frobnicate", *RANGE), ("list", "--from", "2026-03-01"), ("list", *RANGE, "--frobnicate"),
                                ("list", "--from", "2026-02-30", "--to", "2026-03-31"), ("list", "--from", "2026-03-02", "--to", "2026-03-01"),
                                ("list", *RANGE, "--timezone", "Mars/Olympus"), ("list", *RANGE, "--event", "nobody") ]:
            with self.subTest(command=command, args=args):
                self.error(run(good, command, *args), 2)
        self.error(subprocess.run([ sys.executable, PROGRAM, "list", "/nonexistent/cal.json", *RANGE ],
                                  capture_output=True, text=True, timeout=30), 2)

    #   Usage Errors: options of another command, and invalid values of the options of "free"
    def test_error_usage_free(self) -> None:
        for command, *args in [ ("free", "--event", "e"), ("list", "--min", "30m"), ("conflicts", "--hours", "09:00-17:00"),
                                ("free", "--hours", "17:00-09:00"), ("free", "--hours", "09:00-24:30"), ("free", "--min", "1d"),
                                ("free", "--min", "0m"), ("free", "--weekdays", "MO,XX") ]:
            with self.subTest(command=command, args=args):
                self.error(run({ "events": [ event("2026-03-02T09:00") ] }, command, *RANGE, *args), 2)

    #   Data Errors: the file as a whole, which is checked also where the command does not need it
    def test_error_data_file(self) -> None:
        for calendar in [ "{ nonsense", {}, { "events": [], "zone": "UTC" }, { "events": [], "timezone": "Mars/Olympus" },
                          { "events": [ { "start": "2026-03-02" } ] } ]:
            with self.subTest(calendar=calendar):
                self.error(run(calendar, "list", *RANGE), 3)
        self.error(run({ "events": [ event("2026-03-02"), event("2026-03-03") ] }, "list", *RANGE), 3, "event e")
        events = [ event("2026-03-02T09:00") | { "id": "good" }, event("2030-03-02T09:00", { "freq": "never" }) | { "id": "bad" } ]
        self.error(run({ "events": events }, "list", *RANGE, "--event", "good"), 3, "event bad")

    #   Data Errors: the values of an event
    def test_error_data_event(self) -> None:
        for bad in [ event("2026-02-30"), event("2026-03-02T25:00"), event("2026-03-02", timezone="UTC"),
                     event("2026-03-02", duration="2h"), event("2026-03-02T09:00", duration="0m"), event("2026-03-02T09:00", duration="30m1h"),
                     event("2026-03-02T09:00", removed=[ "2026-03-02" ]), event("2026-03-02T09:00", colour="red"),
                     event("2026-03-02T09:00", busy="yes"),
                     event("2026-03-02T09:00", overrides=[ { "occurrence": "2026-03-02T09:00", "start": "2026-03-03" } ]),
                     event("2026-03-02", overrides=[ { "occurrence": "2026-03-02" }, { "occurrence": "2026-03-02", "title": "x" } ]) ]:
            with self.subTest(event=bad):
                self.error(run({ "events": [ bad ] }, "list", *RANGE), 3, "event e")

    #   Data Errors: the combinations in a rule
    def test_error_data_rule(self) -> None:
        for rule in [ {}, { "freq": "hourly" }, { "freq": "daily", "count": 0 }, { "freq": "daily", "interval": 0 },
                      { "freq": "daily", "count": 3, "until": "2026-04-01" }, { "freq": "daily", "nth": "1MO" },
                      { "freq": "monthly", "weekdays": [ "MO" ] }, { "freq": "weekly", "weekdays": [] },
                      { "freq": "monthly", "nth": "6MO" }, { "freq": "monthly", "nth": "1MO", "monthEnd": "last" },
                      { "freq": "daily", "until": "2026-04-01T09:00" } ]:
            with self.subTest(rule=rule):
                self.error(run({ "events": [ event("2026-03-02T09:00", rule) ] }, "list", *RANGE), 3, "event e")

    #   Data Errors, Splits, Split Order: the combinations in a split
    def test_error_data_split(self) -> None:
        daily = { "freq": "daily" }
        for bad in [ event("2026-03-02T09:00", splits=[ { "from": "2026-03-03T09:00", "title": "x" } ]),
                     event("2026-03-02T09:00", daily, splits=[ { "from": "2026-03-02T09:00", "title": "x" } ]),
                     event("2026-03-02T09:00", daily, splits=[ { "from": "2026-03-04T09:00", "title": "x" }, { "from": "2026-03-04T09:00" } ]),
                     event("2026-03-02", daily, splits=[ { "from": "2026-03-04", "time": "10:00" } ]),
                     event("2026-03-02T09:00", daily, splits=[ { "from": "2026-03-04T09:00", "start": "2026-03-04T10:00" } ]) ]:
            with self.subTest(event=bad):
                self.error(run({ "events": [ bad ] }, "list", *RANGE), 3, "event e")

    #   Empty Results: the three messages
    def test_error_empty_results(self) -> None:
        self.check("list", [], "2026-03-02", "2026-03-02", [ "no occurrences" ])
        self.check("conflicts", [], "2026-03-02", "2026-03-02", [ "no conflicts" ])
        self.check("free", [ event("2026-03-02", busy=True) ], "2026-03-02", "2026-03-02", [ "no free slots" ])


class TestStructure(unittest.TestCase):

    def read(self, name: str) -> str:
        with open(os.path.join(PROJECT, name), encoding="utf-8") as file:
            return file.read()

    #   Package, Entry Point, Errors: the modules, the thin wrapper, and the exceptions
    def test_struct_package(self) -> None:
        found = sorted(os.path.basename(name)[:-3] for name in glob.glob(os.path.join(PROJECT, "agendalib", "*.py")))
        self.assertEqual(found, MODULES)
        text = self.read("agenda.py")
        self.assertLessEqual(len([ line for line in text.splitlines() if line.strip() != "" ]), 10)
        self.assertIn("agendalib", text)
        for name in [ "UsageError", "DataError" ]:
            self.assertRegex(self.read("agendalib/errors.py"), rf"(?m)^class {name}\b")
        for module in MODULES:
            if module != "cli":
                self.assertNotIn("sys.exit(", self.read(f"agendalib/{module}.py"), module)

    #   Unit Tests, CLI Tests, Green Suite: the own tests exist and pass
    def test_struct_own_suite(self) -> None:
        for name in [ "times", "rules", "series", "query", "cli" ]:
            self.assertTrue(os.path.isfile(os.path.join(PROJECT, "tests", f"test_{name}.py")), name)
        result = subprocess.run([ sys.executable, "-m", "unittest", "discover", "-s", "tests" ], cwd=PROJECT,
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    #   README, ChangeLog: the usage section and the entry
    def test_struct_docs(self) -> None:
        self.assertEqual(len(re.findall(r"(?m)^## Usage\s*$", self.read("README.md"))), 1)
        self.assertIn("0.1.0", self.read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()
