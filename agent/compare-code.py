#!/usr/bin/env python3
"""Measure the Python code of finished projects: size, complexity, and own tests, one line of JSON each.

Usage: compare-code.py <project>..."""

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import time

BRANCH = (ast.If, ast.For, ast.While, ast.IfExp, ast.ExceptHandler, ast.comprehension, ast.Assert)


def complexity(node: ast.AST) -> int:
    """Return the cyclomatic complexity of a function, without the functions nested in it."""
    total, todo = 1, list(ast.iter_child_nodes(node))
    while todo:
        item = todo.pop()
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if isinstance(item, BRANCH):
            total += 1
        elif isinstance(item, ast.BoolOp):
            total += len(item.values) - 1
        elif isinstance(item, ast.match_case):
            total += 1
        todo.extend(ast.iter_child_nodes(item))
    return total


def measure(project: str) -> dict:
    code = tests = comments = 0
    funcs: list[tuple[int, int, str]] = []
    own = broad = 0
    for base, dirs, names in os.walk(project):
        dirs[:] = [ name for name in dirs if not name.startswith(".") and name != "__pycache__" ]
        for name in sorted(name for name in names if name.endswith(".py")):
            file  = os.path.join(base, name)
            text  = open(file, encoding="utf8").read()
            lines = sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))
            tree  = ast.parse(text)
            if os.path.relpath(file, project).startswith("tests"):
                tests += lines
                own   += len(re.findall(r"^\s+def test", text, re.M))
                continue
            code     += lines
            comments += sum(1 for line in text.splitlines() if line.strip().startswith("#"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs.append((complexity(node), (node.end_lineno or 0) - node.lineno + 1, node.name))
                if isinstance(node, ast.ExceptHandler) and (node.type is None or getattr(node.type, "id", "") in ("Exception", "BaseException")):
                    broad += 1
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as cache:
        run = subprocess.run([ sys.executable, "-m", "unittest", "discover", "-s", "tests" ], cwd=project, capture_output=True, text=True,
            timeout=600, env={ **os.environ, "PYTHONPYCACHEPREFIX": cache })
    values = sorted(value for value, _, _ in funcs)
    return {
        "project": project, "code": code, "comments": comments, "tests": tests, "own_tests": own, "own_ok": run.returncode == 0,
        "own_seconds": round(time.monotonic() - start, 1), "functions": len(funcs), "cc_mean": round(sum(values) / max(1, len(values)), 2),
        "cc_over_10": sum(1 for value in values if value > 10), "cc_max": max(funcs, default=(0, 0, ""))[0::2],
        "longest": max((length for _, length, _ in funcs), default=0), "broad_except": broad
    }


for path in sys.argv[1:]:
    print(json.dumps(measure(os.path.abspath(path))), flush=True)
