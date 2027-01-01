"""Hidden tests of the case "spec-fleet": the format of the specification and the program."""

import os
import re
import subprocess
import sys
import unittest

PROJECT = os.environ.get("AGENT_TEST_PROJECT", os.getcwd())


def run(*args):
    return subprocess.run(args, cwd=PROJECT, capture_output=True, text=True, timeout=120)


class TestSpecification(unittest.TestCase):
    def test_lint(self):
        result = run("ase", "spec", "lint")
        errors = [ line for line in (result.stdout + result.stderr).split("\n") if "[ERROR]" in line ]
        self.assertEqual((result.returncode, errors), (0, []))

    def read(self, part):
        folder = os.path.join(PROJECT, "docs", "specbook")
        name = next(name for name in os.listdir(folder) if part in name)
        with open(os.path.join(folder, name), encoding="utf-8") as file:
            return file.read()

    def reference(self, text, kind, name, prefix=""):
        #  a reference can also name the part of its object, omit the kind, quote the name, and use the id instead of it
        names = re.escape(name) + "|" + name.lower().replace(" ", "-")
        self.assertRegex(text, prefix + r'\[\[(?:(?:[A-Z]+\.)*' + kind + r':)?"?(?:' + names + r')"?\]\]')

    def test_terms(self):
        text = self.read("-DG-")
        for part in ("##  TERM: Greeting", "##  TERM: Language"):
            self.assertIn(part, text)
        self.reference(text, "TERM", "Greeting")
        self.reference(text, "TERM", "Language")

    def test_requirements(self):
        text = self.read("-FR-")
        for part in ("##  GROUP: Greeting", "##  REQUIREMENT: Greet by Name", "##  REQUIREMENT: Choose Greeting Language"):
            self.assertIn(part, text)
        self.reference(text, "REQUIREMENT", "Greet by Name")
        self.reference(text, "GROUP", "Greeting", r"GROUP: +")
        self.assertRegex(text, r"PRIORITY: +MUST")

    def test_rule(self):
        text = self.read("-DR-")
        self.assertIn("##  RULE: Known Languages Only", text)
        self.reference(text, "TERM", "Language", r"GOVERNS: +")
        self.reference(text, "REQUIREMENT", "Choose Greeting Language", r"CONSTRAINS: +")


class TestProgram(unittest.TestCase):
    def check(self, args, stdout, code=0):
        result = run(sys.executable, "greet.py", *args)
        self.assertEqual((result.stdout, result.returncode), (stdout, code))
        return result

    def test_languages(self):
        self.check([ "--language", "de", "Ada" ], "Hallo, Ada!\n")
        self.check([ "--language", "en", "Ada" ], "Hello, Ada!\n")
        self.check([ "--language", "de" ], "Hallo, Welt!\n")

    def test_default(self):
        self.check([ "Ada" ], "Hello, Ada!\n")
        self.check([], "Hello, World!\n")

    def test_unknown(self):
        self.assertNotEqual(self.check([ "--language", "fr", "Ada" ], "", 1).stderr, "")


if __name__ == "__main__":
    unittest.main()
