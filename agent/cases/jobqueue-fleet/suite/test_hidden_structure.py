"""Hidden tests of the DESIGN and VERIFICATION points of the plan."""

import ast
import glob
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import PROJECT  # noqa: E402

MODULES = [ "__init__", "errors", "model", "journal", "storage", "queue", "cli" ]


def read(name: str) -> str:
    with open(os.path.join(PROJECT, name), encoding="utf-8") as file:
        return file.read()


#   the names of the modules which a module imports
def imports(module: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(read(f"jobq/{module}.py"))):
        if isinstance(node, ast.Import):
            found |= { alias.name.split(".")[0] for alias in node.names }
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module is not None:
            found.add(node.module.split(".")[0])
    return found


class TestStructure(unittest.TestCase):

    #   ARC: the package with exactly its seven modules
    def test_struct_package(self) -> None:
        found = sorted(os.path.basename(name)[:-3] for name in glob.glob(os.path.join(PROJECT, "jobq/*.py")))
        self.assertEqual(found, sorted(MODULES))

    #   ARC: a thin entry point calling jobq.cli.main()
    def test_struct_entry_point(self) -> None:
        text = read("jobqueue.py")
        self.assertLessEqual(len([ line for line in text.splitlines() if line.strip() != "" ]), 10)
        self.assertIn("main", text)
        self.assertIn("jobq", text)

    #   ARC: sys.exit() only in cli.py
    def test_struct_exit(self) -> None:
        for module in MODULES:
            if module != "cli":
                self.assertNotIn("sys.exit(", read(f"jobq/{module}.py"), module)

    #   ARC: the standard library only, without a database, and the lock only in storage.py
    def test_struct_imports(self) -> None:
        for module in MODULES:
            found = imports(module) - { "jobq" }
            self.assertLessEqual(found, set(sys.stdlib_module_names), module)
            self.assertFalse(found & { "sqlite3", "dbm", "shelve" }, module)
            self.assertEqual("fcntl" in found, module == "storage", module)

    #   TST: the four test modules
    def test_struct_test_modules(self) -> None:
        for name in [ "model", "journal", "storage", "cli" ]:
            self.assertTrue(os.path.isfile(os.path.join(PROJECT, f"tests/test_{name}.py")), name)

    #   TST: the own suite is green
    def test_struct_own_suite(self) -> None:
        result = subprocess.run([ sys.executable, "-m", "unittest", "discover", "-s", "tests" ], cwd=PROJECT,
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertNotIn("Ran 0 tests", result.stderr)

    #   DOC: README usage section and ChangeLog entry
    def test_struct_docs(self) -> None:
        readme = read("README.md")
        self.assertEqual(readme.count("\n## Usage\n"), 1)
        usage  = readme.split("\n## Usage\n")[1]
        for command in [ "add", "claim", "done", "fail", "cancel", "list", "stats", "compact" ]:
            self.assertIn(command, usage)
        self.assertIn("0.1.0", read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()
