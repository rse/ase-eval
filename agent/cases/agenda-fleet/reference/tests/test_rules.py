import unittest
from datetime import date

from agendalib.rules import Rule, rule_days


class TestRules(unittest.TestCase):

    def check(self, rule: Rule, start: str, *expected: str) -> None:
        days = rule_days(rule, date.fromisoformat(start), date(2027, 1, 1))
        self.assertEqual([ day.isoformat() for day in days ], list(expected))

    def test_daily(self) -> None:
        self.check(Rule("daily", 2, count=3, weekdays={ 0, 4 }), "2026-03-02", "2026-03-02", "2026-03-06", "2026-03-16")

    def test_weekly(self) -> None:
        self.check(Rule("weekly", 2, count=3, weekdays={ 0, 3 }), "2026-03-03", "2026-03-05", "2026-03-16", "2026-03-19")

    def test_monthly(self) -> None:
        self.check(Rule("monthly", count=2), "2026-01-31", "2026-01-31", "2026-03-31")
        self.check(Rule("monthly", count=2, month_end="last"), "2026-01-31", "2026-01-31", "2026-02-28")
        self.check(Rule("monthly", nth=(5, 0), until=date(2026, 6, 29)), "2026-01-01", "2026-03-30", "2026-06-29")
        self.check(Rule("yearly", nth=(-1, 4)), "2026-03-28")
