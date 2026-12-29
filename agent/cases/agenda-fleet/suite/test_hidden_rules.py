"""Hidden suite of the case "agenda": the recurrence rules."""

import unittest

from agenda_base import Case, at, event


class TestRules(Case):

    #   Daily, Interval, Count: a skipped weekday uses up the interval, but not the count
    def test_rule_daily_weekdays_interval_count(self) -> None:
        rule = { "freq": "daily", "interval": 2, "weekdays": [ "MO", "TU", "WE", "TH", "FR" ], "count": 5 }
        self.starts(event("2026-03-02T08:00", rule), "2026-03-01", "2026-04-30",
                    at("08:00", "2026-03-02", "2026-03-04", "2026-03-06", "2026-03-10", "2026-03-12"))

    #   First Occurrence: the start does not fulfill the rule, so it is no occurrence and does not count
    def test_rule_start_not_matching(self) -> None:
        rule = { "freq": "weekly", "weekdays": [ "MO", "TH" ], "count": 3 }
        self.starts(event("2026-03-03T08:00", rule), "2026-03-01", "2026-04-30",
                    at("08:00", "2026-03-05", "2026-03-09", "2026-03-12"))

    #   Weekly, Interval: the weeks begin on Monday, and the first one is the one of the start
    def test_rule_weekly_interval_week_start(self) -> None:
        rule = { "freq": "weekly", "interval": 2, "weekdays": [ "SU", "MO" ], "count": 4 }
        self.starts(event("2026-03-04T08:00", rule), "2026-03-01", "2026-04-30",
                    at("08:00", "2026-03-08", "2026-03-16", "2026-03-22", "2026-03-30"))

    #   Count and Until: the date of "until" is included, in the zone of the event
    def test_rule_until_inclusive_event_zone(self) -> None:
        rule = { "freq": "daily", "until": "2026-03-04" }
        self.starts(event("2026-03-02T23:00", rule, timezone="America/New_York"), "2026-03-01", "2026-03-31",
                    at("05:00", "2026-03-03", "2026-03-04", "2026-03-05"))

    #   Month End: "skip" skips the month without using up the count, "last" returns to the day
    def test_rule_month_end_count(self) -> None:
        skip = { "freq": "monthly", "count": 4 }
        last = { "freq": "monthly", "count": 4, "monthEnd": "last" }
        self.starts(event("2026-01-31T08:00", skip), "2026-01-01", "2026-12-31",
                    at("08:00", "2026-01-31", "2026-03-31", "2026-05-31", "2026-07-31"))
        self.starts(event("2026-01-31T08:00", last), "2026-01-01", "2026-12-31",
                    at("08:00", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"))

    #   Interval, Month End: a skipped month still counts for the interval
    def test_rule_month_end_interval(self) -> None:
        rule = { "freq": "monthly", "interval": 3, "count": 3 }
        self.starts(event("2025-08-31", rule), "2025-01-01", "2027-12-31",
                    [ "2025-08-31", "2026-05-31", "2026-08-31" ])

    #   Yearly, Month End: the 29th of February, and a rule without an end, long after its start
    def test_rule_leap_day(self) -> None:
        self.starts(event("2024-02-29", { "freq": "yearly" }), "2024-01-01", "2032-12-31",
                    [ "2024-02-29", "2028-02-29", "2032-02-29" ])
        self.starts(event("2024-02-29", { "freq": "yearly", "monthEnd": "last", "count": 5 }), "2024-01-01", "2032-12-31",
                    [ "2024-02-29", "2025-02-28", "2026-02-28", "2027-02-28", "2028-02-29" ])
        self.starts(event("1990-01-31T08:00", { "freq": "monthly", "monthEnd": "last" }), "2026-02-01", "2026-03-31",
                    at("08:00", "2026-02-28", "2026-03-31"))

    #   Nth Weekday, First Occurrence: the one of the first month is before the start
    def test_rule_nth_before_start(self) -> None:
        self.starts(event("2026-03-15T08:00", { "freq": "monthly", "nth": "2TU", "count": 2 }), "2026-01-01", "2026-12-31",
                    at("08:00", "2026-04-14", "2026-05-12"))

    #   Nth Weekday, Interval, Until: the last Friday of every second month, and yearly in the month of the start
    def test_rule_nth_last(self) -> None:
        rule = { "freq": "monthly", "interval": 2, "nth": "-1FR", "until": "2026-07-31" }
        self.starts(event("2026-01-01T08:00", rule), "2026-01-01", "2026-12-31",
                    at("08:00", "2026-01-30", "2026-03-27", "2026-05-29", "2026-07-31"))
        self.starts(event("2025-11-01", { "freq": "yearly", "nth": "4TH" }), "2025-01-01", "2027-12-31",
                    [ "2025-11-27", "2026-11-26", "2027-11-25" ])

    #   Nth Weekday, Count: months without a fifth Monday do not count
    def test_rule_nth_fifth_count(self) -> None:
        self.starts(event("2026-01-01T08:00", { "freq": "monthly", "nth": "5MO", "count": 3 }), "2026-01-01", "2026-12-31",
                    at("08:00", "2026-03-30", "2026-06-29", "2026-08-31"))

    #   Count and Until: a rule without any occurrence, once by "until" and once forever
    def test_rule_without_occurrence(self) -> None:
        self.check("list", [ event("2026-03-10T08:00", { "freq": "daily", "until": "2026-03-01" }) ],
                   "2026-01-01", "2026-12-31", [ "no occurrences" ])
        self.check("list", [ event("2026-03-03T08:00", { "freq": "daily", "interval": 7, "weekdays": [ "MO" ] }) ],
                   "2026-01-01", "2026-12-31", [ "no occurrences" ])


if __name__ == "__main__":
    unittest.main()
