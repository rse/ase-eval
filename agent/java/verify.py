#!/usr/bin/env python3
"""verify.py -- verify the hidden suite of a Java case without any agent: the reference (an overlay on
the start project) has to pass, the start project has to fail, and each planted defect has to be found.

Usage: verify.py <case-dir> [--jobs <n>] [--variant <name>] [--repeat <n>] [--only <pattern>] [<defect> ...]

"defects.json" of the case is a list of [ <name>, <file>, <original text, occurring once>, <defective text> ],
where a name starting with "race-" is a defect which has to be found in each repetition."""

import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("case", type=pathlib.Path)
parser.add_argument("defects", nargs="*")
parser.add_argument("--jobs", type=int, default=3)
parser.add_argument("--variant", default="")
parser.add_argument("--repeat", type=int, default=1, help="repetitions of the race defects")
parser.add_argument("--only", default="", help="only the tests with this text in their names")
args    = parser.parse_args()
case    = args.case.resolve()
work    = pathlib.Path(tempfile.mkdtemp(prefix="ase-java-verify-", dir="/var/tmp"))
defects = json.loads((case / "defects.json").read_text())
source  = case.parent / json.loads((case / "case.json").read_text()).get("from", case.name)


def project(name: str, reference: bool, change: tuple | None = None) -> pathlib.Path:
    path = work / name
    shutil.copytree(source / "tree", path)
    if reference:
        shutil.copytree(case / "reference", path, dirs_exist_ok=True)
    if change is not None:
        file, old, new = change
        text = (path / file).read_text()
        if text.count(old) != 1:
            sys.exit(f"defect {name}: original text occurs {text.count(old)} times in {file}")
        (path / file).write_text(text.replace(old, new))
    return path


def run(name: str, path: pathlib.Path, fast: bool) -> tuple[str, str, str]:
    env    = { **os.environ, "AGENT_TEST_PROJECT": str(path), "AGENT_TEST_VARIANT": args.variant, "PYTHONDONTWRITEBYTECODE": "1" }
    if fast:
        env["AGENT_TEST_FAST"] = "1"
    result = subprocess.run([ sys.executable, "-m", "unittest", "discover", "-s", str(case / "suite"), *([ "-k", args.only ] if args.only else []) ], env=env, capture_output=True, text=True)
    (work / f"{name}.log").write_text(result.stdout + result.stderr)
    found  = re.findall(r"^(?:FAIL|ERROR): (\S+)", result.stderr, re.M)
    return name, result.stderr.strip().split("\n")[-1], ", ".join(dict.fromkeys(found))


runs = []
if not args.defects or "reference" in args.defects:

    #   the tests of requests at the same time must never fail by chance, too
    for i in range(args.repeat if args.only else 1):
        label = "reference" if i == 0 else f"reference-{i + 1}"
        runs.append((label, project(label, True), True))
if not args.defects or "start" in args.defects:
    runs.append(("start", project("start", False), False))
for name, *change in defects:
    if not args.defects or name in args.defects:
        for i in range(args.repeat if name.startswith("race-") else 1):
            label = name if i == 0 else f"{name}-{i + 1}"
            runs.append((label, project(label, True, tuple(change)), False))
bad = 0
with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
    jobs = { pool.submit(run, name, path, not name.startswith(("reference", "start"))): good for name, path, good in runs }
    for job in concurrent.futures.as_completed(jobs):
        name, last, found = job.result()

        #   a defect which does not even start tells nothing about the tests
        ok   = last.startswith("OK") == jobs[job] and not (name != "start" and "setUpModule" in found)
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {name}: {last}{f' -- {found[:200]}' if found else ''}", flush=True)
if bad == 0:
    shutil.rmtree(work)
else:
    print(f"{bad} unexpected result(s), logs kept in {work}")
sys.exit(1 if bad else 0)
