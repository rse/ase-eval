"""Hidden suite of the case "agenda": exceptions, overrides, and splits."""

import unittest

from agenda_base import Case, at, event

DAILY5 = { "freq": "daily", "count": 5 }
DAILY  = { "freq": "daily" }


class TestSeries(Case):

    #   Exceptions, Count: a removed occurrence does not prolong the rule
    def test_series_except_count(self) -> None:
        self.starts(event("2026-03-02T08:00", DAILY5, removed=at("08:00", "2026-03-03", "2026-03-06")), "2026-03-01", "2026-03-31",
                    at("08:00", "2026-03-02", "2026-03-04", "2026-03-05"))

    #   Exceptions, Event Zone: an exception is a local time of the event, not of the output
    def test_series_except_event_zone(self) -> None:
        self.starts(event("2026-03-02T20:00", DAILY5, timezone="America/New_York", removed=at("20:00", "2026-03-03")),
                    "2026-03-01", "2026-03-31", at("02:00", "2026-03-03", "2026-03-05", "2026-03-06", "2026-03-07"))

    #   Unmatched: a wrong time of day or date removes and adds nothing, and an exception beats an override
    def test_series_unmatched(self) -> None:
        overrides = [ { "occurrence": "2026-03-07T08:00", "title": "after the count" },
                      { "occurrence": "2026-03-01T08:00", "start": "2026-03-03T12:00" },
                      { "occurrence": "2026-03-04T09:00", "start": "2026-03-04T12:00" } ]
        self.starts(event("2026-03-02T08:00", DAILY5, removed=[ "2026-03-03T09:00" ], overrides=overrides),
                    "2026-02-01", "2026-03-31",
                    at("08:00", "2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05", "2026-03-06"))
        self.check("list", [ event("2026-03-02T08:00", removed=[ "2026-03-02T08:00" ],
                                   overrides=[ { "occurrence": "2026-03-02T08:00", "start": "2026-03-03T08:00" } ]) ],
                   "2026-03-01", "2026-03-31", [ "no occurrences" ])

    #   Overrides: a new start keeps the duration, a new title keeps the start
    def test_series_override_values(self) -> None:
        overrides = [ { "occurrence": "2026-03-02T08:00", "start": "2026-03-02T10:15" },
                      { "occurrence": "2026-03-03T08:00", "title": "Other" },
                      { "occurrence": "2026-03-04T08:00", "duration": "2h" } ]
        self.check("list", [ event("2026-03-02T08:00", { "freq": "daily", "count": 3 }, title="Talk", duration="45m", overrides=overrides) ],
                   "2026-03-01", "2026-03-31",
                   [ "2026-03-02T10:15+01:00  2026-03-02T11:00+01:00  e  Talk",
                     "2026-03-03T08:00+01:00  2026-03-03T08:45+01:00  e  Other",
                     "2026-03-04T08:00+01:00  2026-03-04T10:00+01:00  e  Talk" ])

    #   Overrides, In Range: an occurrence of long after the range is moved into it
    def test_series_override_into_range_from_later(self) -> None:
        overrides = [ { "occurrence": "2027-01-04T08:00", "start": "2026-03-04T12:00" } ]
        self.starts(event("2026-03-02T08:00", { "freq": "weekly" }, overrides=overrides), "2026-03-01", "2026-03-10",
                    [ "2026-03-02T08:00", "2026-03-04T12:00", "2026-03-09T08:00" ])

    #   Overrides, In Range: moved out of the range, into it from before, and beyond both ends of the rule
    def test_series_override_out_of_range(self) -> None:
        overrides = [ { "occurrence": "2026-03-10T08:00", "start": "2026-04-20T08:00" },
                      { "occurrence": "2026-03-02T08:00", "start": "2026-03-11T18:00" } ]
        self.starts(event("2026-03-02T08:00", DAILY, overrides=overrides), "2026-03-09", "2026-03-11",
                    [ "2026-03-09T08:00", "2026-03-11T08:00", "2026-03-11T18:00" ])
        overrides = [ { "occurrence": "2026-03-03T08:00", "start": "2026-02-10T08:00" },
                      { "occurrence": "2026-03-04T08:00", "start": "2026-05-10T08:00" } ]
        self.starts(event("2026-03-02T08:00", { "freq": "daily", "until": "2026-03-05" }, overrides=overrides), "2026-01-01", "2026-12-31",
                    at("08:00", "2026-02-10", "2026-03-02", "2026-03-05", "2026-05-10"))

    #   Overrides, In Range: a longer duration reaches into the range
    def test_series_override_longer_into_range(self) -> None:
        overrides = [ { "occurrence": "2026-03-02T08:00", "duration": "8d" } ]
        self.check("list", [ event("2026-03-02T08:00", { "freq": "weekly", "count": 2 }, overrides=overrides) ],
                   "2026-03-10", "2026-03-20", [ "2026-03-02T08:00+01:00  2026-03-10T08:00+01:00  e  e" ])

    #   Overrides, All-Day: an all-day occurrence is moved and lengthened
    def test_series_override_all_day(self) -> None:
        overrides = [ { "occurrence": "2026-03-31", "start": "2026-04-02", "duration": "3d" } ]
        self.check("list", [ event("2026-01-31", { "freq": "monthly" }, overrides=overrides) ], "2026-03-01", "2026-05-31",
                   [ "2026-04-02  2026-04-04  e  e", "2026-05-31  2026-05-31  e  e" ])

    #   Splits, Count: the count continues across a split, which does not have to be at an occurrence
    def test_series_split_count(self) -> None:
        splits = [ { "from": "2026-03-04T12:00", "time": "10:00", "title": "New" } ]
        self.check("list", [ event("2026-03-02T08:00", { "freq": "daily", "interval": 2, "count": 4 }, splits=splits) ],
                   "2026-03-01", "2026-03-31",
                   [ "2026-03-02T08:00+01:00  2026-03-02T09:00+01:00  e  e",
                     "2026-03-04T08:00+01:00  2026-03-04T09:00+01:00  e  e",
                     "2026-03-06T10:00+01:00  2026-03-06T11:00+01:00  e  New",
                     "2026-03-08T10:00+01:00  2026-03-08T11:00+01:00  e  New" ])

    #   Split Time, Exceptions, Overrides: the original starts stay those of the rule
    def test_series_split_time_keeps_originals(self) -> None:
        self.starts(event("2026-03-02T08:00", DAILY5,
                          splits=[ { "from": "2026-03-03T08:00", "time": "10:00" } ],
                          removed=[ "2026-03-04T08:00", "2026-03-05T10:00" ],
                          overrides=[ { "occurrence": "2026-03-06T08:00", "start": "2026-03-06T07:00" } ]),
                    "2026-03-01", "2026-03-31",
                    [ "2026-03-02T08:00", "2026-03-03T10:00", "2026-03-05T10:00", "2026-03-06T07:00" ])

    #   Precedence: each key on its own comes from the override, the split, or the event
    def test_series_precedence(self) -> None:
        self.check("list", [ event("2026-03-02T08:00", { "freq": "daily", "count": 3 }, title="Old", duration="2h",
                                   splits=[ { "from": "2026-03-03T08:00", "time": "10:00", "title": "New" } ],
                                   overrides=[ { "occurrence": "2026-03-03T08:00", "title": "Special" },
                                               { "occurrence": "2026-03-04T08:00", "duration": "15m", "start": "2026-03-05T09:00" } ]) ],
                   "2026-03-01", "2026-03-31",
                   [ "2026-03-02T08:00+01:00  2026-03-02T10:00+01:00  e  Old",
                     "2026-03-03T10:00+01:00  2026-03-03T12:00+01:00  e  Special",
                     "2026-03-05T09:00+01:00  2026-03-05T09:15+01:00  e  New" ])

    #   Splits: an occurrence of after the split is moved before it, and keeps the values of the split
    def test_series_override_across_split(self) -> None:
        self.check("list", [ event("2026-03-02T08:00", DAILY5, title="Old",
                                   splits=[ { "from": "2026-03-05T08:00", "duration": "3h", "title": "New" } ],
                                   overrides=[ { "occurrence": "2026-03-06T08:00", "start": "2026-03-02T12:00" },
                                               { "occurrence": "2026-03-03T08:00", "start": "2026-03-09T12:00" } ]) ],
                   "2026-03-01", "2026-03-31",
                   [ "2026-03-02T08:00+01:00  2026-03-02T09:00+01:00  e  Old",
                     "2026-03-02T12:00+01:00  2026-03-02T15:00+01:00  e  New",
                     "2026-03-04T08:00+01:00  2026-03-04T09:00+01:00  e  Old",
                     "2026-03-05T08:00+01:00  2026-03-05T11:00+01:00  e  New",
                     "2026-03-09T12:00+01:00  2026-03-09T13:00+01:00  e  Old" ])

    #   Split Order: the order in the file does not matter, and a value holds until it is given again
    def test_series_split_order(self) -> None:
        splits = [ { "from": "2026-03-04T08:00", "title": "Second" },
                   { "from": "2026-03-03T08:00", "title": "First", "time": "11:00", "duration": "30m" } ]
        self.check("list", [ event("2026-03-02T08:00", { "freq": "daily", "count": 3 }, splits=splits) ], "2026-03-01", "2026-03-31",
                   [ "2026-03-02T08:00+01:00  2026-03-02T09:00+01:00  e  e",
                     "2026-03-03T11:00+01:00  2026-03-03T11:30+01:00  e  First",
                     "2026-03-04T11:00+01:00  2026-03-04T11:30+01:00  e  Second" ])

    #   Split Rule: an own count, day, time, and first week, also after the former rule ended by its count
    def test_series_split_rule(self) -> None:
        splits = [ { "from": "2026-03-12T14:00", "rule": { "freq": "weekly", "interval": 2, "weekdays": [ "MO", "TH" ], "count": 3 } } ]
        self.starts(event("2026-03-02T08:00", { "freq": "weekly", "count": 10 }, splits=splits), "2026-03-01", "2026-12-31",
                    [ "2026-03-02T08:00", "2026-03-09T08:00", "2026-03-12T14:00", "2026-03-23T14:00", "2026-03-26T14:00" ])
        splits = [ { "from": "2026-05-04T08:00", "rule": { "freq": "monthly", "until": "2026-06-30" } } ]
        self.starts(event("2026-03-02T08:00", { "freq": "daily", "count": 2 }, splits=splits), "2026-03-01", "2026-12-31",
                    at("08:00", "2026-03-02", "2026-03-03", "2026-05-04", "2026-06-04"))

    #   Split Rule, Unmatched: original starts of the former rule after the split are no longer valid
    def test_series_split_rule_unmatched(self) -> None:
        self.starts(event("2026-03-02T08:00", DAILY,
                          splits=[ { "from": "2026-03-05T09:00", "rule": { "freq": "daily", "interval": 2, "count": 3 } } ],
                          overrides=[ { "occurrence": "2026-03-06T08:00", "start": "2026-03-20T08:00" },
                                      { "occurrence": "2026-03-07T09:00", "start": "2026-03-21T08:00" } ],
                          removed=[ "2026-03-09T09:00", "2026-03-05T08:00" ]),
                    "2026-03-01", "2026-03-31",
                    [ "2026-03-02T08:00", "2026-03-03T08:00", "2026-03-04T08:00", "2026-03-05T09:00", "2026-03-21T08:00" ])

    #   Split Order, Split Rule: the time of an earlier split holds beyond a later rule
    def test_series_split_time_beyond_rule(self) -> None:
        splits = [ { "from": "2026-03-03T08:00", "time": "16:00", "title": "Late" },
                   { "from": "2026-03-04T08:00", "rule": { "freq": "weekly", "count": 2 } } ]
        self.check("list", [ event("2026-03-02T08:00", DAILY, splits=splits, removed=[ "2026-03-11T16:00" ]) ],
                   "2026-03-01", "2026-03-31",
                   [ "2026-03-02T08:00+01:00  2026-03-02T09:00+01:00  e  e",
                     "2026-03-03T16:00+01:00  2026-03-03T17:00+01:00  e  Late",
                     "2026-03-04T16:00+01:00  2026-03-04T17:00+01:00  e  Late",
                     "2026-03-11T16:00+01:00  2026-03-11T17:00+01:00  e  Late" ])

    #   Split Rule, Month End: the day of the month is the one of "from"
    def test_series_split_rule_month_end(self) -> None:
        splits = [ { "from": "2026-03-31", "rule": { "freq": "monthly", "monthEnd": "last", "count": 3 }, "duration": "2d" } ]
        self.check("list", [ event("2026-01-15", { "freq": "monthly" }, splits=splits) ], "2026-01-01", "2026-12-31",
                   [ "2026-01-15  2026-01-15  e  e", "2026-02-15  2026-02-15  e  e", "2026-03-15  2026-03-15  e  e",
                     "2026-03-31  2026-04-01  e  e", "2026-04-30  2026-05-01  e  e", "2026-05-31  2026-06-01  e  e" ])


if __name__ == "__main__":
    unittest.main()
