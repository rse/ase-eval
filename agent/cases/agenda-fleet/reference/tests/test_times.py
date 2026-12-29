import unittest
from datetime import datetime, timezone

from agendalib.times import end_of, parse_duration, parse_zone, resolve

ZONE = parse_zone("Europe/Berlin")


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


class TestTimes(unittest.TestCase):

    def test_resolve(self) -> None:
        self.assertEqual(resolve(datetime(2026, 3, 29, 2, 30), ZONE), utc(2026, 3, 29, 1, 30))
        self.assertEqual(resolve(datetime(2026, 10, 25, 2, 30), ZONE), utc(2026, 10, 25, 0, 30))

    def test_durations(self) -> None:
        start = resolve(datetime(2026, 3, 28, 12, 0), ZONE)
        self.assertEqual(end_of(start, parse_duration("1d"), ZONE), utc(2026, 3, 29, 10, 0))
        self.assertEqual(end_of(start, parse_duration("24h"), ZONE), utc(2026, 3, 29, 11, 0))
        for text in [ "", "0m", "1h1d", "1.5h", " 1h" ]:
            self.assertRaises(ValueError, parse_duration, text)

    def test_zones(self) -> None:
        for name in [ "", "Nowhere", "../etc/passwd", "Europe", None ]:
            self.assertRaises(ValueError, parse_zone, name)
