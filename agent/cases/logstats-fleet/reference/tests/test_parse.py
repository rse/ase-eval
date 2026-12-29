import unittest

from accesslog import parse

LINE = '192.0.2.1 - - [05/Mar/2026:00:30:00 +0100] "GET /a?b HTTP/1.1" 200 - "-" "x"'


class TestParse(unittest.TestCase):
    def test_combined(self) -> None:
        entry = parse.parse_line(LINE)
        self.assertEqual((entry.host, entry.method, entry.path, entry.status, entry.size), ("192.0.2.1", "GET", "/a", 200, 0))
        self.assertEqual(entry.time.isoformat(), "2026-03-04T23:30:00+00:00")

    def test_json(self) -> None:
        entry = parse.parse_line('{"time": "2026-03-05T00:00:00Z", "host": "h", "method": "GET", "path": "/", "status": 200}')
        self.assertEqual((entry.path, entry.size), ("/", 0))

    def test_malformed(self) -> None:
        for line in [ "x", "{", LINE.replace("05/Mar", "31/Feb"), LINE.replace(" 200 ", " 600 "), LINE + " " ]:
            with self.subTest(line=line), self.assertRaises(parse.Malformed):
                parse.parse_line(line)
