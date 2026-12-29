"""Hidden suite of the case "agenda": time zones, daylight saving, and durations. The clocks
change in Berlin on 2026-03-29 and 2026-10-25, and in New York on 2026-03-08 and 2026-11-01."""

import unittest

from agenda_base import Case, at, event


class TestTimes(Case):

    #   Calendar File, Time Format: the default zone is UTC
    def test_time_default_zone(self) -> None:
        self.check("list", [ event("2026-07-01T09:00") ], "2026-07-01", "2026-07-01",
                   [ "2026-07-01T09:00+00:00  2026-07-01T10:00+00:00  e  e" ], zone=None)

    #   Event Zone, Output Zone: the event keeps its local time, while the output shifts
    def test_time_zones_shift(self) -> None:
        self.check("list", [ event("2026-03-06T09:00", { "freq": "daily", "interval": 3, "count": 2 }, timezone="America/New_York") ],
                   "2026-03-01", "2026-03-31",
                   [ "2026-03-06T19:30+05:30  2026-03-06T20:30+05:30  e  e", "2026-03-09T18:30+05:30  2026-03-09T19:30+05:30  e  e" ],
                   "--timezone", "Asia/Kolkata")

    #   Range Options: the range is the one of the output zone
    def test_time_range_output_zone(self) -> None:
        item = event("2026-03-02T00:30", { "freq": "daily", "count": 3 })
        self.starts(item, "2026-03-02", "2026-03-02", [ "2026-03-02T00:30" ])
        self.starts(item, "2026-03-02", "2026-03-02", [ "2026-03-01T23:30", "2026-03-02T23:30" ], "--timezone", "UTC")

    #   Local Times, Original Start: a nonexistent start is moved on this day only, while exceptions name the original one
    def test_time_gap_start(self) -> None:
        self.check("list", [ event("2026-03-28T02:30", { "freq": "daily", "count": 3 }) ], "2026-03-01", "2026-04-30",
                   [ "2026-03-28T02:30+01:00  2026-03-28T03:30+01:00  e  e",
                     "2026-03-29T03:30+02:00  2026-03-29T04:30+02:00  e  e",
                     "2026-03-30T02:30+02:00  2026-03-30T03:30+02:00  e  e" ])
        self.starts(event("2026-03-28T02:30", { "freq": "daily", "count": 3 }, removed=[ "2026-03-29T03:30" ]), "2026-03-29", "2026-03-29",
                    [ "2026-03-29T03:30" ])
        self.starts(event("2026-03-28T02:30", { "freq": "daily", "count": 3 }, removed=[ "2026-03-29T02:30" ]), "2026-03-29", "2026-03-29",
                    [])

    #   Local Times: a repeated start is the first one, and an hour later it is the same time again
    def test_time_repeated_start(self) -> None:
        self.check("list", [ event("2026-10-25T02:30") ], "2026-10-25", "2026-10-25",
                   [ "2026-10-25T02:30+02:00  2026-10-25T02:30+01:00  e  e" ])

    #   Timed Duration: a day keeps the time of day, 24 hours do not
    def test_time_day_versus_24h(self) -> None:
        for duration, spring, autumn in [ ("1d", "12:00", "12:00"), ("24h", "13:00", "11:00") ]:
            self.check("list", [ event("2026-03-28T12:00", duration=duration) ], "2026-03-28", "2026-03-28",
                       [ f"2026-03-28T12:00+01:00  2026-03-29T{spring}+02:00  e  e" ])
            self.check("list", [ event("2026-10-24T12:00", duration=duration) ], "2026-10-24", "2026-10-24",
                       [ f"2026-10-24T12:00+02:00  2026-10-25T{autumn}+01:00  e  e" ])

    #   Timed Duration: first the days, then the really elapsed hours
    def test_time_days_and_hours(self) -> None:
        self.check("list", [ event("2026-03-28T01:30", duration="1d1h") ], "2026-03-28", "2026-03-28",
                   [ "2026-03-28T01:30+01:00  2026-03-29T03:30+02:00  e  e" ])
        self.check("list", [ event("2026-10-23T23:30", duration="1d4h") ], "2026-10-24", "2026-10-24",
                   [ "2026-10-23T23:30+02:00  2026-10-25T02:30+01:00  e  e" ])

    #   Timed Duration, Local Times: the days lead to a nonexistent or repeated time, or begin after a moved start
    def test_time_days_end_in_gap(self) -> None:
        self.check("list", [ event("2026-03-28T02:15", duration="1d") ], "2026-03-28", "2026-03-28",
                   [ "2026-03-28T02:15+01:00  2026-03-29T03:15+02:00  e  e" ])
        self.check("list", [ event("2026-10-24T02:15", duration="1d30m") ], "2026-10-24", "2026-10-24",
                   [ "2026-10-24T02:15+02:00  2026-10-25T02:45+02:00  e  e" ])
        self.check("list", [ event("2026-03-29T02:30", duration="1d") ], "2026-03-29", "2026-03-29",
                   [ "2026-03-29T03:30+02:00  2026-03-30T03:30+02:00  e  e" ])

    #   Timed Duration, Event Zone: the days are those of the event zone, not of the output zone
    def test_time_days_event_zone(self) -> None:
        self.check("list", [ event("2026-03-07T12:00", duration="1d", timezone="America/New_York") ], "2026-03-07", "2026-03-07",
                   [ "2026-03-07T18:00+01:00  2026-03-08T17:00+01:00  e  e" ])

    #   Split Time, Local Times: the new time of a split does not exist on one of the days
    def test_time_split_into_gap(self) -> None:
        self.starts(event("2026-03-27T01:00", { "freq": "daily", "count": 4 }, splits=[ { "from": "2026-03-28T01:00", "time": "02:30" } ]),
                    "2026-03-01", "2026-04-30",
                    [ "2026-03-27T01:00", "2026-03-28T02:30", "2026-03-29T03:30", "2026-03-30T02:30" ])

    #   Overrides, Timed Duration: a moved occurrence of a day gets its end across the change of the clocks
    def test_time_override_across_change(self) -> None:
        overrides = [ { "occurrence": "2026-03-20T18:00", "start": "2026-03-28T20:00" } ]
        self.check("list", [ event("2026-03-20T18:00", duration="1d2h", overrides=overrides) ], "2026-03-01", "2026-04-30",
                   [ "2026-03-28T20:00+01:00  2026-03-29T22:00+02:00  e  e" ])

    #   All-Day Duration: the days are those of any output zone, and the range includes them there
    def test_time_all_day_any_zone(self) -> None:
        for zone in [ "Pacific/Auckland", "America/Los_Angeles" ]:
            self.check("list", [ event("2026-03-10", duration="2d") ], "2026-03-11", "2026-03-11",
                       [ "2026-03-10  2026-03-11  e  e" ], "--timezone", zone)
            self.check("list", [ event("2026-03-10", duration="2d") ], "2026-03-12", "2026-03-12",
                       [ "no occurrences" ], "--timezone", zone)

    #   Local Times: 00:00 does not exist in Havana on 2024-03-10
    def test_time_midnight_gap(self) -> None:
        self.check("free", [ event("2024-03-09", busy=True), event("2024-03-10T12:00", duration="2h") | { "id": "f" } ],
                   "2024-03-09", "2024-03-10",
                   [ "2024-03-10T01:00-04:00  2024-03-10T12:00-04:00  660m", "2024-03-10T14:00-04:00  2024-03-11T00:00-04:00  600m" ],
                   zone="America/Havana")

    #   In Range: the end is exclusive on both sides, and nothing is cut off
    def test_time_range_borders(self) -> None:
        events = [ event("2026-03-01T22:00", duration="2h") | { "id": "a" }, event("2026-03-01T22:00", duration="2h1m") | { "id": "b" },
                   event("2026-03-03T23:59", duration="2d") | { "id": "c" }, event("2026-03-04T00:00") | { "id": "d" } ]
        self.check("list", events, "2026-03-02", "2026-03-03",
                   [ "2026-03-01T22:00+01:00  2026-03-02T00:01+01:00  b  b", "2026-03-03T23:59+01:00  2026-03-05T23:59+01:00  c  c" ])

    #   List Order: by start, end, id, and original start, with all-day occurrences at their 00:00
    def test_time_list_order(self) -> None:
        events = [ event("2026-03-02T00:00") | { "id": "z" }, event("2026-03-02") | { "id": "y" }, event("2026-03-02T00:00") | { "id": "x" },
                   event("2026-03-02T00:00", { "freq": "daily", "count": 2 }, duration="2h", overrides=[
                       { "occurrence": "2026-03-02T00:00", "title": "first" },
                       { "occurrence": "2026-03-03T00:00", "title": "a second", "start": "2026-03-02T00:00" } ]) | { "id": "w" } ]
        found = [ line.split("  ", 2)[2] for line in self.lines("list", events, "2026-03-02", "2026-03-02") ]
        self.assertEqual(found, [ "x  x", "z  z", "w  first", "w  a second", "y  y" ])


if __name__ == "__main__":
    unittest.main()
