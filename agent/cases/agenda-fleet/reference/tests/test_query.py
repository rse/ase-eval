import unittest
from datetime import date, timedelta

from agendalib.model import parse_calendar
from agendalib.query import Range, find_conflicts, find_free, find_items

EVENTS = [ { "id": "a", "start": "2026-03-02T09:00" }, { "id": "b", "start": "2026-03-02T09:30" },
           { "id": "c", "start": "2026-03-02T10:30" }, { "id": "d", "start": "2026-03-02" } ]


class TestQuery(unittest.TestCase):

    def setUp(self) -> None:
        self.calendar = parse_calendar({ "events": EVENTS })
        self.span     = Range(date(2026, 3, 2), date(2026, 3, 2), self.calendar.zone)

    def test_items(self) -> None:
        self.assertEqual([ item.occurrence.event.id for item in find_items(self.calendar, self.span) ], [ "d", "a", "b", "c" ])

    def test_conflicts(self) -> None:
        self.assertEqual([ item[2:] for item in find_conflicts(self.calendar, self.span) ], [ ("a", "b") ])

    def test_free(self) -> None:
        hours = (timedelta(hours=8), timedelta(hours=12))
        slots = find_free(self.calendar, self.span, hours, { 0 }, timedelta(minutes=30))
        self.assertEqual([ (start.hour, end.hour) for start, end in slots ], [ (8, 9), (11, 12) ])
