#!/usr/bin/env python3
"""Measure the speed of a finished MiniDB, as the best of three rounds in milliseconds, one line of JSON.

Usage: speed.py <project>"""

import json
import os
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.abspath(sys.argv[1]))
import minidb  # noqa: E402

SETUP = [
    "CREATE TABLE c (id INTEGER PRIMARY KEY, name TEXT, grp INTEGER)",
    "CREATE TABLE o (id INTEGER PRIMARY KEY, cid INTEGER, amount REAL)",
    "INSERT INTO c VALUES " + ", ".join(f"({i}, 'name{i}', {i % 7})" for i in range(300)),
    "INSERT INTO o VALUES " + ", ".join(f"({i}, {i * 7 % 300}, {i % 97}.5)" for i in range(3000))
]
WORK = {
    "key lookup":  [ f"SELECT amount FROM o WHERE id = {i * 13 % 3000}" for i in range(200) ],
    "full filter": [ "SELECT COUNT(*) FROM o WHERE amount > 50 AND cid < 100" ] * 5,
    "join":        [ "SELECT c.name, o.amount FROM o JOIN c ON c.id = o.cid WHERE c.grp = 3" ] * 2,
    "group":       [ "SELECT cid, SUM(amount) FROM o GROUP BY cid ORDER BY cid" ] * 3,
    "commits":     [ f"INSERT INTO c VALUES ({i}, 'new', 1)" for i in range(1000, 1050) ]
}
best: dict[str, float] = {}
for _ in range(3):
    with tempfile.TemporaryDirectory() as tmp:
        with minidb.connect(os.path.join(tmp, "speed")) as db:
            for statement in SETUP:
                db.execute(statement)
            for name, statements in WORK.items():
                start = time.perf_counter()
                for statement in statements:
                    db.execute(statement)
                best[name] = min(best.get(name, 1e9), (time.perf_counter() - start) * 1000)
print(json.dumps({ name: round(value, 1) for name, value in best.items() }))
