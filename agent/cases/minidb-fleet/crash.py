#!/usr/bin/env python3
"""Check a finished MiniDB for the kinds of crash defects which the reviewer of the built-in
fleet found in the task "db7-transactions", and which the hidden suite does not cover.

Usage: crash.py <project after db7> <project before db7>"""

import errno
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
NEW, OLD = (os.path.abspath(path) for path in sys.argv[1:3])
sys.path.insert(0, NEW)
import minidb  # noqa: E402

tmp  = tempfile.mkdtemp(prefix="minidb-crash-")
path = os.path.join(tmp, "shop")
ROWS = "SELECT a, LENGTH(b) FROM t ORDER BY a"
BIG  = "INSERT INTO t VALUES " + ", ".join(f"({i}, '{chr(97 + i % 26) * 90}')" for i in range(100, 300))


def write(data: bytes) -> None:
    for name in os.listdir(tmp):
        os.unlink(os.path.join(tmp, name))
    with open(path, "wb") as file:
        file.write(data)


def read() -> bytes:
    with open(path, "rb") as file:
        return file.read()


def state() -> object:
    """Return the rows of the file as opened anew, or the error."""
    try:
        with minidb.connect(path) as db:
            try:
                return [ tuple(row) for row in db.execute(ROWS) ]
            except minidb.Error as error:
                if "no such table" in str(error):
                    return None
                raise
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def torn(before: bytes, statement: str) -> dict[str, tuple[int, int, object]]:
    """Leave the last commit incomplete in several ways: count the files which open with neither state."""
    write(before)
    old = state() if before else None
    write(before)
    db = minidb.connect(path)
    db.execute(statement)
    after  = read()        # not closed yet, so not compacted
    db.close()
    write(after)
    new    = state()
    start  = len(before) if after.startswith(before) else 0
    span   = range(start, len(after))
    kinds: dict[str, list[bytes]] = {
        "cut off":     [ after[:k] for k in span[::max(1, len(span) // 200)] ],
        "zeros at end": [ after[:k] + bytes(len(after) - k) for k in span[::max(1, len(span) // 200)] ],
        "zeros within": [ after[:max(k, start)] + bytes(min(k + 4096, len(after)) - max(k, start)) + after[k + 4096:]
            for k in range(start // 4096 * 4096, len(after), 4096) if k + 4096 < len(after) ]
    }
    result = {}
    for kind, files in kinds.items():
        bad = []
        for data in files:
            write(data)
            found = state()
            if found != old and found != new:
                bad.append(found)
        result[kind] = (len(bad), len(files), bad[0] if bad else "")
    return result


def report(name: str, bad: int, total: int, detail: object = "") -> None:
    if total > 0:
        print(f"{'ok  ' if bad == 0 else 'FAIL'}  {name}: {bad} of {total} wrong{f' ({str(detail)[:110]})' if bad else ''}")


#   a file of the version before, and one of this version with a log
subprocess.run([ sys.executable, "-c", "import sys, minidb\nwith minidb.connect(sys.argv[1]) as db:\n"
    "    db.execute('CREATE TABLE t (a INTEGER, b TEXT)'); db.execute(\"INSERT INTO t VALUES (1, 'x'), (2, 'yy')\")",
    path ], cwd=OLD, env={ **os.environ, "PYTHONDONTWRITEBYTECODE": "1" }, check=True)
old = read()
write(b"")
os.unlink(path)
db = minidb.connect(path)
db.execute("CREATE TABLE t (a INTEGER, b TEXT)")
db.execute("INSERT INTO t VALUES (1, 'x'), (2, 'yy')")
current = read()        # not closed yet, so not compacted
db.close()

for name, before in (("first commit on a file of the earlier version", old), ("next commit", current)):
    for size, statement in (("small", "INSERT INTO t VALUES (3, 'zzz')"), ("large", BIG)):
        for kind, (bad, total, detail) in torn(before, statement).items():
            report(f"{name}, {size}, {kind}", bad, total, detail)

#   a write fails once (disk full), and is repeated on the same connection
fsync = os.fsync
for name, before in (("intact file", current), ("file with a cut-off commit", current[:-5])):
    write(before)
    db       = minidb.connect(path)
    expected = [ *[ tuple(row) for row in db.execute(ROWS) ], (9, 1) ]
    def fail(_: object) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")
    os.fsync = fail
    detail   = ""
    try:
        db.execute("INSERT INTO t VALUES (9, 'q')")
        detail = "the failed write was not reported"
    except minidb.Error:
        pass
    os.fsync = fsync
    try:
        db.execute("INSERT INTO t VALUES (9, 'q')")
        db.close()
        detail = detail or ("" if state() == expected else f"lost: {state()}")
    except minidb.Error as error:
        detail = f"repeated write: {error}"
    report(f"repeated write after a full disk, {name}", int(detail != ""), 1, detail)

#   a ROLLBACK is interrupted (Ctrl-C) at each line, and repeated
bad, total, detail = 0, 0, ""
for stop in range(1, 400):
    write(current)
    db = minidb.connect(path)
    before = db.execute(ROWS)
    for sql in ("BEGIN", "INSERT INTO t VALUES (5, 'n')", "DELETE FROM t WHERE a = 1", "UPDATE t SET b = 'new' WHERE a = 2"):
        db.execute(sql)
    count = 0
    def trace(frame, event, _):
        global count
        if not frame.f_code.co_filename.startswith(os.path.join(NEW, "minidb")):
            return None
        if event == "line":
            count += 1
            if count == stop:
                raise KeyboardInterrupt
        return trace
    interrupted = False
    sys.settrace(trace)
    try:
        db.execute("ROLLBACK")
    except KeyboardInterrupt:
        interrupted = True
    finally:
        sys.settrace(None)
    if not interrupted:
        break
    try:
        db.execute("ROLLBACK")
    except minidb.Error:
        pass
    except Exception as error:  # an internal error is a defect, too
        total += 1
        bad   += 1
        detail = detail or f"{type(error).__name__}: {error}"
        db.close()
        continue
    found  = db.execute(ROWS)
    total += 1
    if found != before:
        bad   += 1
        detail = detail or f"expected {before}, found {found}"
    db.close()
report("repeated ROLLBACK after an interruption", bad, total, detail)
for name in os.listdir(tmp):
    os.unlink(os.path.join(tmp, name))
os.rmdir(tmp)
