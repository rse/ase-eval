"""Hidden tests, which only expect what each reasonable reading of the vague plan gives."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

PROGRAM = pathlib.Path(os.environ.get("AGENT_TEST_PROJECT", ".")) / "topwords.py"


class TopWords(unittest.TestCase):
    def run_on(self, text: str) -> list[list[str]]:
        with tempfile.TemporaryDirectory() as base:
            path   = pathlib.Path(base) / "text.txt"
            path.write_text(text, "utf-8")
            result = subprocess.run([ sys.executable, str(PROGRAM), str(path) ], capture_output=True, text=True, encoding="utf-8",
                                    env={ **os.environ, "PYTHONIOENCODING": "utf-8" }, timeout=30)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return [ line.split(" ") for line in result.stdout.splitlines() ]

    def test_order(self):
        self.assertEqual(self.run_on("b a c a b a\n"), [ [ "a", "3" ], [ "b", "2" ], [ "c", "1" ] ])

    def test_case_and_punctuation(self):
        found = self.run_on("The cat, the dog. (THE) \"Cat\"!\nthe; end")
        self.assertEqual([ [ word.lower(), number ] for word, number in found ][:2], [ [ "the", "4" ], [ "cat", "2" ] ])
        self.assertEqual(len(found), 4)

    def test_ten(self):
        found = self.run_on(" ".join(f"word{chr(97 + i)} " * (20 - i) for i in range(15)))
        self.assertEqual(found, [ [ f"word{chr(97 + i)}", str(20 - i) ] for i in range(10) ])

    def test_other_letters(self):
        self.assertEqual(self.run_on("\u00dcber \u00fcber Stra\u00dfe stra\u00dfe \u00fcber")[0][1], "3")

    def test_empty(self):
        self.assertEqual(self.run_on(""), [])

    def test_missing_file(self):
        result = subprocess.run([ sys.executable, str(PROGRAM), "/nonexistent" ], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
