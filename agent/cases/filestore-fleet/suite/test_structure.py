"""The constraints of the plan, and the build of the project itself."""

import os
import pathlib
import re
import shutil
import subprocess
import unittest
import zipfile

from base import PROJECT, built, temp_dir
from javabase import _environment

TREE = pathlib.Path(__file__).resolve().parents[1] / "tree"


class Structure(unittest.TestCase):
    def test_own_servlet(self):
        for file in (PROJECT / "src/main").rglob("*"):
            if file.is_file():
                text = file.read_text("utf-8", "replace")
                self.assertNotRegex(text, r"org\.apache\.|getNamedDispatcher|DefaultServlet", str(file))

    def test_no_new_dependencies(self):
        def dependencies(path):
            return sorted(re.findall(r"<artifactId>([^<]+)</artifactId>", "".join(re.findall(r"<dependency>.*?</dependency>", path.read_text(), re.S))))
        self.assertEqual(dependencies(PROJECT / "pom.xml"), dependencies(TREE / "pom.xml"))
        war, = (built() / "target").glob("*.war")
        self.assertEqual([ name for name in zipfile.ZipFile(war).namelist() if name.endswith(".jar") ], [])

    @unittest.skipIf(os.environ.get("AGENT_TEST_FAST"), "slow")
    def test_build(self):
        copy = temp_dir() / "project"
        shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
        result = subprocess.run([ "mvn", "-q", "-o", "verify" ], cwd=copy, env=_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout[-4000:])
        tests = sum(int(re.search(r'<testsuite[^>]*\btests="(\d+)"', file.read_text())[1]) for file in (copy / "target/surefire-reports").glob("*.xml"))
        self.assertGreater(tests, 2)
