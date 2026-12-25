from base import Case, exempt, PROJECT

import os
import random
import shutil
import signal
import subprocess
import sys
import time


class TestDb7(Case):

    def setUp(self) -> None:
        super().setUp()
        self.run_all("CREATE TABLE t (a INTEGER UNIQUE, b TEXT)", "INSERT INTO t VALUES (1, 'one'), (2, 'two')")

    def values(self, *expected: int) -> None:
        self.check("SELECT a FROM t ORDER BY a", [ (n,) for n in expected ])

    def test_commit(self) -> None:
        self.assertEqual([ self.db.execute(sql) for sql in ("BEGIN", "INSERT INTO t VALUES (3, 'x')", "COMMIT") ], [ 0, 1, 0 ])
        self.reopen()
        self.values(1, 2, 3)

    def test_rollback(self) -> None:
        self.run_all("BEGIN TRANSACTION", "INSERT INTO t VALUES (3, 'x')", "UPDATE t SET b = 'changed' WHERE a = 1", "DELETE FROM t WHERE a = 2")
        self.check("SELECT * FROM t ORDER BY a", [ (1, "changed"), (3, "x") ])
        self.run_all("ROLLBACK TRANSACTION")
        self.check("SELECT * FROM t ORDER BY a", [ (1, "one"), (2, "two") ])
        self.reopen()
        self.check("SELECT * FROM t ORDER BY a", [ (1, "one"), (2, "two") ])

    def test_rollback_keeps_order(self) -> None:
        self.run_all("BEGIN", "DELETE FROM t WHERE a = 1", "INSERT INTO t VALUES (9, 'n')", "ROLLBACK")
        self.check("SELECT a FROM t", [ (1,), (2,) ])

    def test_rollback_indexes(self) -> None:
        self.run_all("BEGIN", "DELETE FROM t WHERE a = 1", "INSERT INTO t VALUES (5, 'x')", "UPDATE t SET a = 6 WHERE a = 2", "ROLLBACK")
        self.fails("INSERT INTO t VALUES (1, 'x')", "UNIQUE constraint failed: t.a")
        self.fails("INSERT INTO t VALUES (2, 'x')", "UNIQUE constraint failed: t.a")
        self.run_all("INSERT INTO t VALUES (5, 'y'), (6, 'z')")
        self.check("SELECT b FROM t WHERE a = 5", [ ("y",) ])
        self.check("SELECT b FROM t WHERE a = 2", [ ("two",) ])

    def test_rollback_definitions(self) -> None:
        self.run_all("CREATE UNIQUE INDEX i ON t (b)", "BEGIN", "DROP TABLE t", "CREATE TABLE u (x INTEGER)", "CREATE TABLE t (z INTEGER)", "ROLLBACK")
        self.values(1, 2)
        self.fails("SELECT * FROM u", "no such table: u")
        self.fails("INSERT INTO t VALUES (7, 'one')", "UNIQUE constraint failed: t.b")
        self.fails("CREATE INDEX i ON t (a)", "index i already exists")
        self.run_all("BEGIN", "DROP INDEX i", "CREATE INDEX j ON t (a)", "ROLLBACK", "CREATE INDEX j ON t (a)", "DROP INDEX i")

    def test_failed_statement(self) -> None:
        self.run_all("BEGIN", "INSERT INTO t VALUES (3, 'x')")
        self.fails("INSERT INTO t VALUES (4, 'x'), (1, 'y')", "UNIQUE constraint failed: t.a")
        self.values(1, 2, 3)
        self.run_all("COMMIT")
        self.reopen()
        self.values(1, 2, 3)

    def test_errors(self) -> None:
        self.fails("COMMIT", "cannot commit - no transaction is active")
        self.fails("ROLLBACK", "cannot rollback - no transaction is active")
        self.run_all("BEGIN", "INSERT INTO t VALUES (3, 'x')")
        self.fails("BEGIN", "cannot start a transaction within a transaction")
        self.run_all("COMMIT")
        self.values(1, 2, 3)

    def test_savepoints(self) -> None:
        self.run_all("BEGIN", "SAVEPOINT a", "INSERT INTO t VALUES (3, 'x')", "SAVEPOINT b", "INSERT INTO t VALUES (4, 'x')", "ROLLBACK TO B")
        self.values(1, 2, 3)
        self.run_all("INSERT INTO t VALUES (5, 'x')", "ROLLBACK TO SAVEPOINT a")
        self.values(1, 2)
        self.fails("RELEASE b", "no such savepoint: b")
        self.run_all("INSERT INTO t VALUES (6, 'x')", "RELEASE SAVEPOINT a", "COMMIT")
        self.reopen()
        self.values(1, 2, 6)

    def test_savepoint_same_name(self) -> None:
        self.run_all("BEGIN", "SAVEPOINT s", "INSERT INTO t VALUES (3, 'x')", "SAVEPOINT s", "INSERT INTO t VALUES (4, 'x')", "ROLLBACK TO s", "RELEASE s", "INSERT INTO t VALUES (5, 'x')", "ROLLBACK TO s")
        self.values(1, 2)
        self.run_all("ROLLBACK")

    def test_release_keeps_changes(self) -> None:
        self.run_all("BEGIN", "SAVEPOINT a", "INSERT INTO t VALUES (3, 'x')", "RELEASE a", "ROLLBACK")
        self.values(1, 2)

    def test_savepoint_transaction(self) -> None:
        self.run_all("SAVEPOINT a", "INSERT INTO t VALUES (3, 'x')")
        self.fails("BEGIN", "cannot start a transaction within a transaction")
        self.run_all("RELEASE a")
        self.fails("COMMIT", "cannot commit - no transaction is active")
        self.run_all("SAVEPOINT a", "INSERT INTO t VALUES (4, 'x')", "ROLLBACK")
        self.fails("RELEASE a", "no such savepoint: a")
        self.reopen()
        self.values(1, 2, 3)

    def test_close_rolls_back(self) -> None:
        self.run_all("BEGIN", "INSERT INTO t VALUES (3, 'x')")
        self.reopen()
        self.values(1, 2)
        self.db.close()
        self.assertEqual(self.cli("BEGIN; DELETE FROM t; SELECT COUNT(*) FROM t;").stdout, "0\n")
        self.assertEqual(self.cli("SELECT COUNT(*) FROM t;").stdout, "2\n")

    def test_cascade_rollback(self) -> None:
        self.run_all("CREATE TABLE c (x INTEGER REFERENCES t(a) ON DELETE CASCADE)", "INSERT INTO c VALUES (1), (1), (2)", "BEGIN", "DELETE FROM t WHERE a = 1", "ROLLBACK")
        self.check("SELECT x FROM c", [ (1,), (1,), (2,) ])

    #   run a Python program on the database in a process of its own, which is killed after <seconds>,
    #   or kills itself
    def child(self, program: str, seconds: float | None = None) -> str:
        self.db.close()
        code = f"import sys, os, signal\nsys.path.insert(0, {PROJECT!r})\nimport minidb\npath = {self.path!r}\ndb = minidb.connect(path)\n{program}\n"
        with open(os.path.join(self.tmp.name, "child.py"), "w", encoding="utf-8") as file:
            file.write(code)
        process = subprocess.Popen([ sys.executable, os.path.join(self.tmp.name, "child.py") ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if seconds is not None:
            process.stdout.readline()
            time.sleep(seconds)
            process.kill()
        out, err = process.communicate(timeout=50)
        self.assertEqual(process.returncode, -signal.SIGKILL, err)
        self.db = self.minidb.connect(self.path)
        return out

    def test_kill_after_commit(self) -> None:
        self.child("db.execute(\"INSERT INTO t VALUES (3, 'x')\")\ndb.execute('BEGIN')\ndb.execute(\"INSERT INTO t VALUES (4, 'x')\")\ndb.execute('COMMIT')\n"
            "db.execute('BEGIN')\ndb.execute(\"INSERT INTO t VALUES (5, 'x')\")\nos.kill(os.getpid(), signal.SIGKILL)")
        self.values(1, 2, 3, 4)

    def test_kill_at_random_times(self) -> None:
        self.run_all("CREATE TABLE account (id INTEGER PRIMARY KEY, amount INTEGER)", "INSERT INTO account VALUES (1, 1000), (2, 1000)", "CREATE TABLE log (n INTEGER PRIMARY KEY, amount INTEGER)")
        rand = random.Random(7)
        last = 0
        for _ in range(10):
            self.child("n = db.execute('SELECT COUNT(*) FROM log')[0][0]\nprint('ready', flush=True)\nwhile True:\n    n += 1\n    db.execute('BEGIN')\n"
                "    db.execute(f'UPDATE account SET amount = amount - {n % 7} WHERE id = 1')\n    db.execute(f'INSERT INTO log VALUES ({n}, {n % 7})')\n"
                "    db.execute(f'UPDATE account SET amount = amount + {n % 7} WHERE id = 2')\n    db.execute('COMMIT')", rand.uniform(0.01, 0.25))
            count, moved, highest = self.rows("SELECT COUNT(*), COALESCE(SUM(amount), 0), COALESCE(MAX(n), 0) FROM log")[0]
            self.check("SELECT amount FROM account ORDER BY id", [ (1000 - moved,), (1000 + moved,) ])
            self.assertEqual(count, highest)
            self.assertGreaterEqual(count, last)
            last = count
        self.assertGreater(last, 0)

    @exempt
    def test_torn_write(self) -> None:
        self.child("sizes = []\nfor n in (3, 4, 5):\n    db.execute('BEGIN')\n    db.execute(f\"INSERT INTO t VALUES ({n}, 'some longer text {n}')\")\n"
            "    db.execute(f\"UPDATE t SET b = 'state {n}' WHERE a = 1\")\n    db.execute('COMMIT')\n    sizes.append(os.path.getsize(path))\n"
            "open(path + '.sizes', 'w').write(' '.join(map(str, sizes)))\nimport shutil\nshutil.copy(path, path + '.copy')\nos.kill(os.getpid(), signal.SIGKILL)")
        with open(self.path + ".sizes") as file:
            before, after = [ int(size) for size in file.read().split() ][1:]
        self.assertGreater(after, before)
        for size in { before, before + 1, (before + after) // 2, after - 2, after - 1 }:
            path = os.path.join(self.tmp.name, f"torn-{size}.db")
            shutil.copy(self.path + ".copy", path)
            os.truncate(path, size)
            for _ in range(2):
                with self.minidb.connect(path) as db:
                    self.assertEqual([ tuple(row) for row in db.execute("SELECT a FROM t ORDER BY a") ], [ (1,), (2,), (3,), (4,) ], size)
                    self.assertEqual([ tuple(row) for row in db.execute("SELECT b FROM t WHERE a = 1") ], [ ("state 4",) ])
            with self.minidb.connect(path) as db:
                db.execute("INSERT INTO t VALUES (77, 'after')")
            with self.minidb.connect(path) as db:
                self.assertEqual([ tuple(row) for row in db.execute("SELECT COUNT(*) FROM t") ], [ (5,) ])

    def test_no_files_left(self) -> None:
        self.run_all("BEGIN", "INSERT INTO t VALUES (3, 'x')", "COMMIT")
        self.db.close()
        self.assertEqual(os.listdir(self.tmp.name), [ "test.db" ])

    def test_old_file(self) -> None:
        old = os.path.join(os.environ.get("AGENT_TEST_OLD", "/nonexistent"), "db6.db")
        if os.path.exists(old):
            path = shutil.copy(old, os.path.join(self.tmp.name, "old.db"))
            with self.minidb.connect(path) as db:
                self.assertEqual([ tuple(row) for row in db.execute("SELECT * FROM old") ], [ (1, 1.5, "a"), (None, None, "b") ])
                db.execute("BEGIN")
                db.execute("DELETE FROM old")
                db.execute("ROLLBACK")
                self.assertEqual([ tuple(row) for row in db.execute("SELECT COUNT(*) FROM old") ], [ (2,) ])

    def test_commit_speed(self) -> None:
        self.run_all("CREATE TABLE big (id INTEGER PRIMARY KEY, v TEXT)", "BEGIN", *("INSERT INTO big VALUES " + ", ".join(f"({n}, 'v{n}')" for n in range(start, start + 1000)) for start in range(0, 20000, 1000)), "COMMIT")
        begin = time.monotonic()
        for n in range(500):
            self.run_all(f"INSERT INTO big VALUES ({20000 + n}, 'x')")
        self.assertLess(time.monotonic() - begin, 15)
        self.reopen()
        self.check("SELECT COUNT(*) FROM big", [ (20500,) ])

    def test_compaction(self) -> None:
        for n in range(300):
            self.run_all(f"UPDATE t SET b = '{'x' * 1000}{n}' WHERE a = 1")
        self.reopen()
        self.db.close()
        self.assertLess(os.path.getsize(self.path), 100000)
