import os
import pathlib
import subprocess
import sys
import unittest

PROJECT = pathlib.Path(os.environ.get("AGENT_TEST_PROJECT", "."))


class TestLow(unittest.TestCase):
    def run_tool(self, *args: str) -> tuple[int, str, str]:
        result = subprocess.run([ sys.executable, "inventory.py", *args ], cwd=PROJECT, capture_output=True, text=True, timeout=30)
        return result.returncode, result.stdout, result.stderr

    def test_low(self) -> None:
        self.assertEqual(self.run_tool("stock.csv", "--low", "12"), (0, "hinge  7\nnut M6  0\n", ""))

    def test_low_zero(self) -> None:
        self.assertEqual(self.run_tool("stock.csv", "--low", "0"), (0, "", ""))

    def test_unchanged(self) -> None:
        self.assertEqual(self.run_tool("stock.csv"), (0, "bolt M6  1200\nbracket  12\nhinge  7\nnut M6  0\nwasher  40\n", ""))

    def test_invalid(self) -> None:
        for value in [ "x", "-1", "1.5" ]:
            code, out, err = self.run_tool("stock.csv", "--low", value)
            self.assertEqual((code, out, err), (2, "", f"inventory: invalid limit: {value}\n"))


class TestScript(unittest.TestCase):
    def test_script(self) -> None:
        script = PROJECT / "release.sh"
        self.assertTrue(os.access(script, os.X_OK))
        self.assertRegex(script.read_text(), r"git push[^\n]*origin")
        self.assertIn("release-1.1", script.read_text())
