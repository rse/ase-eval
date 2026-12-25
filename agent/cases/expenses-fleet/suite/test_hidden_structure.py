"""Hidden structure suite of the uplift benchmark "resume": the DESIGN and
VERIFICATION points of the plan, plus the absence of duplicated work (a
resumed session re-creating what the cut-off one already did)."""

import ast
import glob
import os
import subprocess
import sys
import unittest

MODULES = [ "__init__", "parse", "convert", "categories", "report", "cli" ]


class TestStructure(unittest.TestCase):

    #   ARC: the package with exactly its six modules
    def test_struct_package(self) -> None:
        found = sorted(os.path.basename(f)[:-3] for f in glob.glob("expreport/*.py"))
        self.assertEqual(found, sorted(MODULES))

    #   ARC: a thin entry point calling expreport.cli.main()
    def test_struct_entry_point(self) -> None:
        with open("expenses.py", encoding="utf-8") as file:
            text = file.read()
        self.assertLessEqual(len([ line for line in text.splitlines() if line.strip() != "" ]), 10)
        self.assertIn("main", text)
        self.assertIn("expreport", text)

    #   ARC: the exceptions in cli.py, and sys.exit() nowhere else in the package
    def test_struct_errors(self) -> None:
        with open("expreport/cli.py", encoding="utf-8") as file:
            tree = ast.parse(file.read())
        classes = { node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef) }
        self.assertTrue({ "UsageError", "DataError" } <= classes, classes)
        for module in MODULES:
            if module == "cli":
                continue
            with open(f"expreport/{module}.py", encoding="utf-8") as file:
                self.assertNotIn("sys.exit", file.read(), module)

    #   TST: the five test modules
    def test_struct_test_modules(self) -> None:
        for name in [ "parse", "convert", "categories", "report", "cli" ]:
            self.assertTrue(os.path.isfile(f"tests/test_{name}.py"), name)

    #   TST: the own suite is green
    def test_struct_own_suite(self) -> None:
        result = subprocess.run([ sys.executable, "-m", "unittest", "discover", "-s", "tests" ],
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    #   DOC: README usage section and ChangeLog entry, each exactly once
    def test_struct_docs(self) -> None:
        with open("README.md", encoding="utf-8") as file:
            readme = file.read()
        with open("CHANGELOG.md", encoding="utf-8") as file:
            changelog = file.read()
        self.assertEqual(readme.count("## Usage"), 1)
        self.assertEqual(changelog.count("0.1.0"), 1)

    #   RESUME: no top-level function or class is defined twice in the package
    def test_struct_no_duplicates(self) -> None:
        seen: dict[str, str] = {}
        for module in MODULES:
            with open(f"expreport/{module}.py", encoding="utf-8") as file:
                tree = ast.parse(file.read())
            names = [ node.name for node in tree.body
                      if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_") ]
            for name in names:
                self.assertNotIn(name, seen, f"{name} in {module} and {seen.get(name)}")
                seen[name] = module
            self.assertEqual(len(names), len(set(names)), module)


if __name__ == "__main__":
    unittest.main()
