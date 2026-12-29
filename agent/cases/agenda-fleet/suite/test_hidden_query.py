"""Hidden suite of the case "agenda": conflicts and free slots."""

import unittest

from agenda_base import Case, event


def named(name: str, *args: object, **keys: object) -> dict:
    return event(*args, **keys) | { "id": name }


class TestQuery(Case):

    #   Conflicts: overlapping occurrences, but no touching ones
    def test_conflict_touching(self) -> None:
        events = [ named("a", "2026-03-02T09:00"), named("b", "2026-03-02T10:00"), named("c", "2026-03-02T10:59", duration="5m") ]
        self.check("conflicts", events, "2026-03-02", "2026-03-02", [ "2026-03-02T10:59+01:00  2026-03-02T11:00+01:00  b  c" ])

    #   Conflict Lines, Event Option: one line per pair in the right order, limited to pairs with the event
    def test_conflict_order(self) -> None:
        events = [ named("a", "2026-03-02T09:30", duration="3h"), named("b", "2026-03-02T09:00", duration="2h"),
                   named("c", "2026-03-02T09:30", duration="1h") ]
        self.check("conflicts", events, "2026-03-02", "2026-03-02",
                   [ "2026-03-02T09:30+01:00  2026-03-02T10:30+01:00  b  c", "2026-03-02T09:30+01:00  2026-03-02T10:30+01:00  c  a",
                     "2026-03-02T09:30+01:00  2026-03-02T11:00+01:00  b  a" ])
        events = [ named("a", "2026-03-02T09:00"), named("b", "2026-03-02T09:30"), named("c", "2026-03-02T09:45") ]
        self.check("conflicts", events, "2026-03-02", "2026-03-02",
                   [ "2026-03-02T09:30+01:00  2026-03-02T10:00+01:00  a  b", "2026-03-02T09:45+01:00  2026-03-02T10:30+01:00  b  c" ],
                   "--event", "b")

    #   Conflicts, Overrides: a moved occurrence conflicts at its new place only, also with its own event
    def test_conflict_moved(self) -> None:
        events = [ named("a", "2026-03-02T09:00", { "freq": "daily", "count": 3 },
                         overrides=[ { "occurrence": "2026-03-02T09:00", "start": "2026-03-04T09:30" } ]),
                   named("b", "2026-03-02T09:00") ]
        self.check("conflicts", events, "2026-03-01", "2026-03-31", [ "2026-03-04T09:30+01:00  2026-03-04T10:00+01:00  a  a" ])

    #   Conflicts, Splits: longer than the interval from the split on, so the event conflicts with itself
    def test_conflict_split_longer(self) -> None:
        events = [ named("a", "2026-03-02T09:00", { "freq": "daily", "count": 4 }, splits=[ { "from": "2026-03-04T09:00", "duration": "1d2h" } ]) ]
        self.check("conflicts", events, "2026-03-01", "2026-03-31", [ "2026-03-05T09:00+01:00  2026-03-05T11:00+01:00  a  a" ])

    #   Conflicts: only common times in the range, but these as a whole
    def test_conflict_range(self) -> None:
        events = [ named("a", "2026-03-02T09:00", duration="3d"), named("b", "2026-03-02T20:00", duration="1h"),
                   named("c", "2026-03-04T20:00", duration="1d"), named("d", "2026-03-04T22:00", duration="2h") ]
        self.check("conflicts", events, "2026-03-05", "2026-03-05", [ "2026-03-04T20:00+01:00  2026-03-05T09:00+01:00  a  c" ])

    #   Busy: an override and a split change it, and it is false by default for all-day events
    def test_conflict_busy(self) -> None:
        events = [ named("day", "2026-03-02", { "freq": "daily" }, overrides=[ { "occurrence": "2026-03-04", "busy": True } ]),
                   named("t", "2026-03-02T09:00", { "freq": "daily", "count": 5 },
                         splits=[ { "from": "2026-03-05T09:00", "busy": False } ]),
                   named("u", "2026-03-02T09:30", { "freq": "daily", "interval": 3, "count": 2 }) ]
        self.check("conflicts", events, "2026-03-01", "2026-03-31",
                   [ "2026-03-02T09:30+01:00  2026-03-02T10:00+01:00  t  u", "2026-03-04T09:00+01:00  2026-03-04T10:00+01:00  day  t" ])

    #   Conflicts, All-Day Duration: the conflict depends on the output zone
    def test_conflict_all_day_zone(self) -> None:
        events = [ named("day", "2026-03-02", busy=True), named("t", "2026-03-03T03:00") ]
        self.check("conflicts", events, "2026-03-01", "2026-03-05", [ "no conflicts" ])
        self.check("conflicts", events, "2026-03-01", "2026-03-05", [ "2026-03-02T21:00-05:00  2026-03-02T22:00-05:00  day  t" ],
                   "--timezone", "America/New_York")

    #   Conflicts, Local Times: two events conflict only since one is moved out of the gap
    def test_conflict_gap(self) -> None:
        events = [ named("a", "2026-03-28T02:15", { "freq": "daily", "count": 3 }, duration="30m"),
                   named("b", "2026-03-28T03:30", { "freq": "daily", "count": 3 }, duration="30m") ]
        self.check("conflicts", events, "2026-03-01", "2026-04-30", [ "2026-03-29T03:30+02:00  2026-03-29T03:45+02:00  a  b" ])

    #   Free Slots, Free Options: hours, weekdays, and a minimum, with overlapping, nested, and touching occurrences
    def test_free_slots(self) -> None:
        events = [ named("a", "2026-03-06T08:00", duration="90m"), named("b", "2026-03-06T10:00", duration="4h"),
                   named("c", "2026-03-06T11:00"), named("d", "2026-03-06T14:00"), named("e", "2026-03-06T16:30", duration="3d") ]
        self.check("free", events, "2026-03-06", "2026-03-10",
                   [ "2026-03-06T09:30+01:00  2026-03-06T10:00+01:00  30m", "2026-03-06T15:00+01:00  2026-03-06T16:30+01:00  90m",
                     "2026-03-09T16:30+01:00  2026-03-09T17:00+01:00  30m", "2026-03-10T09:00+01:00  2026-03-10T17:00+01:00  480m" ],
                   "--hours", "09:00-17:00", "--weekdays", "MO,TU,FR")
        events = [ named("a", "2026-03-02T10:00"), named("b", "2026-03-02T12:30") ]
        self.check("free", events, "2026-03-02", "2026-03-02",
                   [ "2026-03-02T11:00+01:00  2026-03-02T12:30+01:00  90m" ], "--hours", "09:00-14:30", "--min", "1h30m")

    #   Free Slots: the slots of two days are not joined, and the days have 23 and 25 hours
    def test_free_whole_days(self) -> None:
        self.check("free", [], "2026-03-28", "2026-03-29",
                   [ "2026-03-28T00:00+01:00  2026-03-29T00:00+01:00  1440m", "2026-03-29T00:00+01:00  2026-03-30T00:00+02:00  1380m" ])
        self.check("free", [], "2026-10-25", "2026-10-25", [ "2026-10-25T00:00+02:00  2026-10-26T00:00+01:00  1500m" ])

    #   Free Slots, Local Times: windows which begin or end in the gap, or vanish by it
    def test_free_window_in_gap(self) -> None:
        for hours, expected in [ ("02:00-03:00", "no free slots"), ("02:30-03:15", "no free slots"),
                                 ("01:00-02:30", "2026-03-29T01:00+01:00  2026-03-29T03:30+02:00  90m") ]:
            self.check("free", [], "2026-03-29", "2026-03-29", [ expected ], "--hours", hours)

    #   Free Slots: the minimum is really elapsed time, across the repeated hour
    def test_free_repeated_hour(self) -> None:
        events = [ named("a", "2026-10-25T02:30", duration="30m") ]
        self.check("free", events, "2026-10-25", "2026-10-25",
                   [ "2026-10-25T02:00+01:00  2026-10-25T03:00+01:00  60m" ], "--hours", "02:00-03:00", "--min", "40m")

    #   Free Slots, Busy, Exceptions, Overrides: removed, moved, and not busy occurrences leave their time free
    def test_free_after_changes(self) -> None:
        events = [ named("a", "2026-03-02T09:00", { "freq": "daily", "count": 4 }, removed=[ "2026-03-02T09:00" ],
                         overrides=[ { "occurrence": "2026-03-03T09:00", "start": "2026-03-02T10:00" },
                                     { "occurrence": "2026-03-04T09:00", "busy": False } ]) ]
        self.check("free", events, "2026-03-02", "2026-03-05",
                   [ "2026-03-02T09:00+01:00  2026-03-02T10:00+01:00  60m", "2026-03-03T09:00+01:00  2026-03-03T11:00+01:00  120m",
                     "2026-03-04T09:00+01:00  2026-03-04T11:00+01:00  120m", "2026-03-05T10:00+01:00  2026-03-05T11:00+01:00  60m" ],
                   "--hours", "09:00-11:00")

    #   Free Slots, All-Day Duration: a busy all-day event blocks the days of the output zone
    def test_free_all_day(self) -> None:
        self.check("free", [ named("day", "2026-03-02", duration="2d", busy=True) ], "2026-03-01", "2026-03-04",
                   [ "2026-03-01T08:00-08:00  2026-03-01T12:00-08:00  240m", "2026-03-04T08:00-08:00  2026-03-04T12:00-08:00  240m" ],
                   "--timezone", "America/Los_Angeles", "--hours", "08:00-12:00")


if __name__ == "__main__":
    unittest.main()
