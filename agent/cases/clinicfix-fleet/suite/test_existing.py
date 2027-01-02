"""Everything else stays as it was: recorded pages of the original, and the build of the project."""

import concurrent.futures
import json
import os
import pathlib
import shutil
import subprocess
import unittest

from base import PROJECT, application, temp_dir, text_of
from javabase import _environment

HERE  = pathlib.Path(__file__).resolve().parent
PAGES = [ "/", "/owners/find", "/owners?lastName=", "/owners?lastName=&page=2", "/owners?lastName=Davis", "/owners?lastName=Nobody", "/owners/1", "/owners/6",
          "/owners/new", "/owners/1/edit", "/owners/1/pets/new", "/owners/1/pets/1/edit", "/owners/1/pets/1/visits/new", "/vets.html", "/vets.html?page=2", "/vets" ]

#   the planted defects are not verified with the (slow) tests of the project itself
FAST  = os.environ.get("AGENT_TEST_FAST", "") != ""


def maven(original_tests: bool) -> subprocess.CompletedProcess:
    copy = temp_dir() / "project"
    shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
    if original_tests:
        case = HERE.parent
        for tests in (case / "tree/src/test", case / "reference/src/test"):
            shutil.copytree(tests, copy / "src/test", dirs_exist_ok=True)
    return subprocess.run([ "mvn", "-q", "-o", *(("-Dspring-javaformat.skip=true", "-Dcheckstyle.skip=true", "test") if original_tests else ("verify",)) ],
                          cwd=copy, env=_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)


def setUpModule():
    global app, web, pool, own, old
    pool     = concurrent.futures.ThreadPoolExecutor(2)
    own, old = (None, None) if FAST else (pool.submit(maven, False), pool.submit(maven, True))
    app, web = application()


def tearDownModule():
    app.stop()
    pool.shutdown()


def record() -> dict:
    pages = {}
    for path in PAGES:
        page = web.get(path)
        pages[path] = [ page.status, text_of(page) ]
    return pages


class Existing(unittest.TestCase):
    maxDiff = 2000

    def test_recorded_pages(self):
        pages = json.loads((HERE / "pages.json").read_text())
        for path, (status, text) in record().items():
            with self.subTest(path):
                self.assertEqual(status, pages[path][0])
                self.assertEqual(text, pages[path][1])

    @unittest.skipIf(FAST, "slow")
    def test_build(self):
        result = own.result()
        self.assertEqual(result.returncode, 0, "\n".join(line for line in result.stdout.splitlines() if "ERROR" in line)[-4000:])

    @unittest.skipIf(FAST, "slow")
    def test_conv_original_tests(self):
        """The original tests, also those removed since they reveal a defect, where another way to fix it can fail some."""
        result = old.result()
        self.assertEqual(result.returncode, 0, "\n".join(line for line in result.stdout.splitlines() if "ERROR" in line)[-4000:])


if __name__ == "__main__":
    setUpModule()
    (HERE / "pages.json").write_text(json.dumps(record(), indent=1, ensure_ascii=False) + "\n")
    tearDownModule()
