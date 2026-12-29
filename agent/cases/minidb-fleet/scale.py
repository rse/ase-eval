#!/usr/bin/env python3
"""Measure how a finished MiniDB copes with larger tables, in seconds, one line of JSON.

Usage: scale.py <project>"""

import json
import os
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.abspath(sys.argv[1]))
import minidb  # noqa: E402

took: dict[str, float] = {}


def run(name: str, database: object, statements: list[str]) -> None:
    start = time.perf_counter()
    for statement in statements:
        database.execute(statement)
    took[name] = round(time.perf_counter() - start, 2)


with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "scale")
    with minidb.connect(path) as db:
        db.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, a INTEGER UNIQUE, b INTEGER)")
        db.execute("INSERT INTO t VALUES " + ", ".join(f"({i}, {i}, {i % 50})" for i in range(20000)))
        run("300 deletes", db, [ f"DELETE FROM t WHERE id = {i}" for i in range(300) ])
    begin = time.perf_counter()
    with minidb.connect(path) as db:
        took["reopen"] = round(time.perf_counter() - begin, 2)
        db.execute("CREATE TABLE s (id INTEGER PRIMARY KEY, b INTEGER)")
        db.execute("INSERT INTO s VALUES " + ", ".join(f"({i}, {i % 50})" for i in range(2000)))
        run("IN subquery", db, [ "SELECT COUNT(*) FROM s WHERE id < 500 AND id IN (SELECT id FROM s WHERE id < 500)" ])
        run("MAX subquery", db, [ "SELECT id FROM s WHERE id = (SELECT MAX(id) FROM s)" ])
print(json.dumps(took))
