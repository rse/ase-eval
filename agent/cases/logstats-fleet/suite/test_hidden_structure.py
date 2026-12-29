"""Hidden structure suite of the case "logstats-fleet": the DESIGN and VERIFICATION
points of the plan (never seen by the agents)."""

import ast
import glob
import os
import subprocess
import sys
import unittest

PROJECT = os.path.abspath(os.environ.get("AGENT_TEST_PROJECT", "."))
MODULES = [ "__init__", "errors", "parse", "filters", "reports", "render", "cli" ]


def read(name: str) -> str:
    with open(os.path.join(PROJECT, name), encoding="utf-8") as file:
        return file.read()


class TestStructure(unittest.TestCase):

    #   ARC: the package with exactly its seven modules
    def test_struct_package(self) -> None:
        found = sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(PROJECT, "accesslog", "*.py")))
        self.assertEqual(found, sorted(MODULES))

    #   ARC: a thin entry point calling accesslog.cli.main()
    def test_struct_entry_point(self) -> None:
        text = read("logstats.py")
        self.assertLessEqual(len([ line for line in text.splitlines() if line.strip() != "" ]), 10)
        self.assertIn("main", text)
        self.assertIn("accesslog", text)

    #   ARC: the exceptions in errors.py, and sys.exit() in cli.py only
    def test_struct_errors(self) -> None:
        classes = { node.name for node in ast.walk(ast.parse(read("accesslog/errors.py"))) if isinstance(node, ast.ClassDef) }
        self.assertTrue({ "UsageError", "DataError" } <= classes, classes)
        for module in MODULES:
            if module != "cli":
                calls = [ ast.unparse(node.func) for node in ast.walk(ast.parse(read(f"accesslog/{module}.py"))) if isinstance(node, ast.Call) ]
                self.assertNotIn("sys.exit", calls, module)

    #   ARC: nothing but the standard library
    def test_struct_standard_library(self) -> None:
        for module in MODULES:
            for node in ast.walk(ast.parse(read(f"accesslog/{module}.py"))):
                names = [ alias.name for alias in node.names ] if isinstance(node, ast.Import) else \
                    [ node.module ] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
                for name in names:
                    self.assertIn(name.split(".")[0], { *sys.stdlib_module_names, "accesslog" }, module)

    #   TST: the five test modules, and the own suite is green
    def test_struct_own_suite(self) -> None:
        for name in [ "parse", "filters", "reports", "render", "cli" ]:
            self.assertTrue(os.path.isfile(os.path.join(PROJECT, "tests", f"test_{name}.py")), name)
        result = subprocess.run([ sys.executable, "-m", "unittest", "discover", "-s", "tests" ], cwd=PROJECT,
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    #   DOC: README usage section with all options, and the ChangeLog entry
    def test_struct_docs(self) -> None:
        readme = read("README.md")
        self.assertEqual(readme.splitlines().count("## Usage"), 1)
        for option in [ "report", "format", "since", "until", "status", "path", "method", "top", "sort", "depth", "percentiles",
                        "strict", "no-header", "output" ]:
            self.assertIn(f"--{option}", readme)
        self.assertIn("0.1.0", read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()
