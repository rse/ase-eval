import unittest
from datetime import datetime, timezone

from accesslog import reports
from accesslog.parse import Entry


def entry(path: str = "/", size: int = 0, status: int = 200, hour: int = 0) -> Entry:
    return Entry(datetime(2026, 3, 5, hour, 30, tzinfo=timezone.utc), "h", "GET", path, status, size)


class TestReports(unittest.TestCase):
    def test_ratio(self) -> None:
        self.assertEqual((reports.percent(1, 16), reports.ratio(1, 0)), (6.3, 0.0))

    def test_summary(self) -> None:
        rows = dict(reports.summary([ entry(size=1), entry(status=404) ]).rows)
        self.assertEqual((rows["average"], rows["error_rate"], rows["first"]), (0.5, 50.0, "2026-03-05T00:30:00Z"))

    def test_paths(self) -> None:
        report = reports.paths([ entry("/b"), entry("/a/x"), entry("/a/y") ], depth=1)
        self.assertEqual([ row[:2] for row in report.rows ], [ [ "/a", 2 ], [ "/b", 1 ] ])

    def test_hours(self) -> None:
        self.assertEqual([ row[1] for row in reports.hours([ entry(hour=1), entry(hour=3) ]).rows ], [ 1, 0, 1 ])

    def test_sizes(self) -> None:
        rows = reports.sizes([ entry(size=n) for n in range(1, 101) ], [ 55, 7 ]).rows
        self.assertEqual(rows, [ [ "min", 1 ], [ "p7", 7 ], [ "p55", 55 ], [ "max", 100 ] ])
