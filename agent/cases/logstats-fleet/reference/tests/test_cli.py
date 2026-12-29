import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([ sys.executable, "logstats.py", *args ], cwd=ROOT, input=stdin, capture_output=True, text=True)


class TestCli(unittest.TestCase):
    def test_report(self) -> None:
        result = run("access.log", "--report=status", "--no-header", "--status", "404")
        self.assertEqual((result.returncode, result.stdout), (0, "404            1    162  100.0%\n"))

    def test_warning(self) -> None:
        result = run("-", stdin="x\n")
        self.assertEqual((result.returncode, result.stderr), (0, "logstats: warning: 1 malformed line skipped\n"))

    def test_errors(self) -> None:
        for args, code in [ ([], 2), ([ "--top", "0", "-" ], 2), ([ "--rep", "paths", "-" ], 2), ([ "missing" ], 2), ([ "--strict", "-" ], 3) ]:
            with self.subTest(args=args):
                result = run(*args, stdin="x\n")
                self.assertEqual((result.returncode, result.stdout), (code, ""))
                self.assertRegex(result.stderr, r"\Alogstats: error: .*\n\Z")
