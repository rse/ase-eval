import unittest

from accesslog import filters


class TestFilters(unittest.TestCase):
    def test_status(self) -> None:
        self.assertEqual(filters.parse_status("404,5xx,300-303"), [ (404, 404), (500, 599), (300, 303) ])
        for text in [ "", "404,", "6xx", "503-500", "99", "4XX" ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                filters.parse_status(text)

    def test_path(self) -> None:
        self.assertIsNotNone(filters.parse_path("/a*.c").fullmatch("/a/b.c"))
        self.assertIsNone(filters.parse_path("/a.c").fullmatch("/abc"))

    def test_time(self) -> None:
        self.assertEqual(filters.parse_time("2026-03-05").isoformat(), "2026-03-05T00:00:00+00:00")
        with self.assertRaises(ValueError):
            filters.parse_time("2026-02-30")
