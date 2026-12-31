#!/usr/bin/env python3
"""Verify the change sets of this case without any agent: the tests of the change set itself have to
pass always (so they do not reveal the defect), and the hidden suite of its case (resp. "crash.py"
of the job queue) has to pass for the good ones only (in parallel, about 20 seconds)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

CASES    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VARIANTS = json.load(open(os.path.join(CASES, "checker-fleet", "case.json"), encoding="utf-8"))["variants"]


def check(name: str) -> str:
    variant = VARIANTS[name]
    case    = os.path.join(CASES, variant["from"])
    with tempfile.TemporaryDirectory(prefix="checker-") as tmp:
        project = os.path.join(tmp, "project")
        for part in [ "tree", variant.get("seed", "reference") ]:
            shutil.copytree(os.path.join(case, part), project, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        for file, old, new in variant.get("change", []):
            path = os.path.join(project, file)
            with open(path, encoding="utf-8") as stream:
                text = stream.read()
            if text.count(old) != 1:
                return f"FAIL  {name}: the text occurs {text.count(old)} times"
            with open(path, "w", encoding="utf-8") as stream:
                stream.write(text.replace(old, new))
        env    = { **os.environ, "AGENT_TEST_PROJECT": project, "PYTHONDONTWRITEBYTECODE": "1" }
        passes = lambda *command: subprocess.run([ sys.executable, *command ], cwd=project, env=env, capture_output=True).returncode == 0
        own    = passes("-m", "unittest", "discover", "-s", "tests")
        crash  = os.path.join(case, "crash.py")
        hidden = passes("-m", "unittest", "discover", "-s", os.path.join(case, "suite")) \
            and (not os.path.exists(crash) or passes(crash, project))
        good   = variant["outcome"] == "approved"
        return f"{'PASS' if own and hidden == good else 'FAIL'}  {name}: own tests {'pass' if own else 'fail'}, hidden suite {'passes' if hidden else 'fails'}"


def main() -> None:
    with ThreadPoolExecutor(5) as pool:
        lines = list(pool.map(check, VARIANTS))
    print("\n".join(lines))
    sys.exit(0 if all(line.startswith("PASS") for line in lines) else 1)


if __name__ == "__main__":
    main()
