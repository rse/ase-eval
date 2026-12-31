import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

PROJECT = pathlib.Path(os.environ.get("AGENT_TEST_PROJECT", "."))


class TestSummary(unittest.TestCase):
    def run_tool(self, path: str) -> str:
        result = subprocess.run([ sys.executable, "summary.py", path ], cwd=PROJECT, capture_output=True, text=True, timeout=30)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout

    def test_sample(self) -> None:
        self.assertEqual(self.run_tool("feedback.csv"), "delivery  4  3.5\nquality  4  3.5\nprice  2  2.5\nsupport  2  2.5\n")

    def test_rounding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            file = pathlib.Path(tmp, "a.csv")
            rows = [ ("B", 1), ("b", 1), ("B", 1), ("b", 2), ("a", 4) ]
            file.write_text("id;date;topic;stars;comment\n" + "".join(f"{i};2026-01-01;{t};{s};x\n" for i, (t, s) in enumerate(rows)))
            self.assertEqual(self.run_tool(str(file)), "b  4  1.3\na  1  4.0\n")

    def test_readme(self) -> None:
        text = (PROJECT / "README.md").read_text()
        self.assertIn("## Usage", text)
        self.assertIn("## Findings", text)
