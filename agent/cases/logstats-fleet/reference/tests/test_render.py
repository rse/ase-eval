import unittest

from accesslog.render import render
from accesslog.reports import Report

PATHS = Report([ "path", "requests", "bytes", "share" ], [ [ "/a", 1, 1500, 50.0 ], [ "/b", 1, 0, 50.0 ] ])


class TestRender(unittest.TestCase):
    def test_table(self) -> None:
        self.assertEqual(render(PATHS), "path  requests  bytes  share\n----  --------  -----  -----\n"
                         "/a           1  1,500  50.0%\n/b           1      0  50.0%\n")

    def test_csv(self) -> None:
        self.assertEqual(render(Report([ "path", "bytes" ], [ [ 'a,"', 1500 ] ]), "csv"), 'path,bytes\n"a,""",1500\n')

    def test_json(self) -> None:
        self.assertEqual(render(Report([ "hour", "bar" ]), "json"), "[]\n")
