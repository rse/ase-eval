"""The common parts of the hidden suite. A test marked by "exempt" checks a rule where MiniDB
is stricter than SQLite on purpose, so it cannot be verified with the reference."""

import os
import signal
import subprocess
import sys
import tempfile
import unittest

PROJECT   = os.path.abspath(os.environ.get("AGENT_TEST_PROJECT", "."))
REFERENCE = "MINIDB_SUITE" in os.environ
sys.path.insert(0, PROJECT)
sys.path.insert(1, os.path.dirname(os.path.abspath(__file__)))
sys.setrecursionlimit(1000)

exempt = unittest.skipIf(REFERENCE, "stricter than the reference")


class Case(unittest.TestCase):
    timeout = 60

    def setUp(self) -> None:
        import minidb
        self.minidb = minidb
        def alarm(*_: object) -> None:
            raise TimeoutError("test took too long")
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(self.timeout)
        self.addCleanup(signal.alarm, 0)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "test.db")
        self.db   = minidb.connect(self.path)
        self.addCleanup(self.finish)

    def finish(self) -> None:
        try:
            self.db.close()
        except Exception:
            pass

    def reopen(self) -> None:
        self.db.close()
        self.db = self.minidb.connect(self.path)

    def run_all(self, *statements: str) -> None:
        for sql in statements:
            self.db.execute(sql)

    def rows(self, sql: str) -> list:
        return [ tuple(row) for row in self.db.execute(sql) ]

    def value(self, expr: str) -> object:
        return self.rows(f"SELECT {expr}")[0][0]

    #   equal values and equal types, as 1 == 1.0 in Python
    def check(self, sql: str, expected: list, any_order: bool = False) -> None:
        rows = self.rows(sql)
        key  = lambda row: [ (v is not None, isinstance(v, str), v if v is not None else 0) for v in row ]
        if any_order:
            rows, expected = sorted(rows, key=key), sorted(expected, key=key)
        self.assertEqual(rows, expected, sql)
        self.assertEqual([ [ type(v) for v in row ] for row in rows ], [ [ type(v) for v in row ] for row in expected ], sql)

    def exprs(self, *pairs: tuple) -> None:
        for expr, expected in pairs:
            with self.subTest(expr=expr):
                self.check(f"SELECT {expr}", [ (expected,) ])

    def fails(self, sql: str, message: str) -> None:
        with self.assertRaises(self.minidb.Error, msg=sql) as caught:
            self.db.execute(sql)
        self.assertEqual(str(caught.exception), message, sql)

    def cli(self, script: str | None, *args: str, path: str | None = None) -> subprocess.CompletedProcess:
        env = { **os.environ, "PYTHONPATH": PROJECT, "PYTHONIOENCODING": "utf-8" }
        return subprocess.run([ sys.executable, "-m", "minidb", *([ path or self.path, *args ]) ], input=script or "",
                              capture_output=True, text=True, encoding="utf-8", timeout=50, cwd=self.tmp.name, env=env)
