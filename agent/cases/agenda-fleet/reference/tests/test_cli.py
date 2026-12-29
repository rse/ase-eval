import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestCli(unittest.TestCase):

    def run_agenda(self, *args: str) -> tuple[int, int, str]:
        result = subprocess.run([ sys.executable, "agenda.py", *args ], cwd=ROOT, capture_output=True, text=True, timeout=30)
        return result.returncode, len(result.stdout.splitlines()), result.stderr

    def test_commands(self) -> None:
        week = [ "calendar.json", "--from", "2026-03-02", "--to", "2026-03-04" ]
        self.assertEqual(self.run_agenda("list", *week), (0, 3, ""))
        self.assertEqual(self.run_agenda("list", *week, "--event", "review"), (0, 1, ""))
        self.assertEqual(self.run_agenda("conflicts", *week), (0, 1, ""))
        self.assertEqual(self.run_agenda("free", *week, "--hours", "09:00-17:00", "--weekdays", "MO", "--min", "1h"), (0, 1, ""))

    def test_errors(self) -> None:
        for code, args in [ (2, []), (2, [ "missing.json" ]), (3, [ "README.md" ]) ]:
            result = self.run_agenda("list", *args, "--from", "2026-03-02", "--to", "2026-03-04")
            self.assertEqual(result[:2], (code, 0))
            self.assertTrue(result[2].startswith("agenda: error: "))
