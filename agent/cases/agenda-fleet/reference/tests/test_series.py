import unittest
from datetime import date

from agendalib.model import parse_calendar
from agendalib.series import occurrences


class TestSeries(unittest.TestCase):

    def starts(self, **keys: object) -> list[str]:
        event = { "id": "e", "start": "2026-03-02T08:00", "rule": { "freq": "daily", "count": 4 }, **keys }
        found = occurrences(parse_calendar({ "events": [ event ] }).events[0], date(2026, 4, 1))
        return [ item.start.strftime("%d %H:%M") for item in found ]

    def test_exceptions_and_overrides(self) -> None:
        overrides = [ { "occurrence": "2026-03-04T08:00", "start": "2026-03-20T09:00" }, { "occurrence": "2026-03-09T08:00" } ]
        self.assertEqual(self.starts(**{ "except": [ "2026-03-03T08:00" ] }, overrides=overrides), [ "02 08:00", "20 09:00", "05 08:00" ])

    def test_splits(self) -> None:
        splits = [ { "from": "2026-03-05T07:00", "rule": { "freq": "weekly", "count": 2 } }, { "from": "2026-03-04T08:00", "time": "10:00" } ]
        self.assertEqual(self.starts(splits=splits), [ "02 08:00", "03 08:00", "04 10:00", "05 10:00", "12 10:00" ])
