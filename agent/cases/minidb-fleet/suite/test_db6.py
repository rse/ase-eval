from base import Case, exempt

import os
import shutil
import time


class TestDb6(Case):

    def shop(self, cascade: str = " ON DELETE CASCADE") -> None:
        self.run_all("CREATE TABLE customer (id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
            f"CREATE TABLE orders (id INTEGER PRIMARY KEY, customer INTEGER REFERENCES customer(id){cascade})",
            f"CREATE TABLE item (orders INTEGER REFERENCES orders(id){cascade}, what TEXT)",
            "INSERT INTO customer VALUES (1, 'Ann'), (2, 'Bob')", "INSERT INTO orders VALUES (10, 1), (11, 1), (12, 2), (13, NULL)",
            "INSERT INTO item VALUES (10, 'pen'), (10, 'ink'), (12, 'cup')")

    def test_primary_key(self) -> None:
        self.run_all("CREATE TABLE t (id INTEGER PRIMARY KEY, s TEXT)", "INSERT INTO t VALUES (1, 'a')")
        self.fails("INSERT INTO t VALUES (1, 'b')", "UNIQUE constraint failed: t.id")
        self.fails("INSERT INTO t VALUES (NULL, 'b')", "NOT NULL constraint failed: t.id")
        self.fails("INSERT INTO t (s) VALUES ('b')", "NOT NULL constraint failed: t.id")
        self.check("SELECT * FROM t", [ (1, "a") ])

    def test_two_primary_keys(self) -> None:
        self.fails("CREATE TABLE t (a INTEGER PRIMARY KEY, b INTEGER PRIMARY KEY)", "table t has more than one primary key")

    def test_composite_key(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b TEXT, PRIMARY KEY (a, b))", "INSERT INTO t VALUES (1, 'x'), (1, 'y'), (2, 'x')")
        self.fails("INSERT INTO t VALUES (1, 'y')", "UNIQUE constraint failed: t.a, t.b")

    @exempt
    def test_composite_key_null(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b TEXT, PRIMARY KEY (a, b))")
        self.fails("INSERT INTO t VALUES (1, NULL)", "NOT NULL constraint failed: t.b")

    def test_unique(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER UNIQUE, b INTEGER, c INTEGER, UNIQUE (b, c))", "INSERT INTO t VALUES (NULL, 1, NULL), (NULL, 1, NULL), (5, 1, 1)")
        self.fails("INSERT INTO t VALUES (5, 9, 9)", "UNIQUE constraint failed: t.a")
        self.fails("INSERT INTO t VALUES (6, 1, 1)", "UNIQUE constraint failed: t.b, t.c")
        self.fails("UPDATE t SET b = 1, c = 1", "UNIQUE constraint failed: t.b, t.c")

    def test_unique_within_statement(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER UNIQUE)")
        self.fails("INSERT INTO t VALUES (1), (2), (1)", "UNIQUE constraint failed: t.a")
        self.check("SELECT * FROM t", [])
        self.run_all("INSERT INTO t VALUES (1), (2)")

    def test_freed_value(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER UNIQUE)", "INSERT INTO t VALUES (1), (2)", "DELETE FROM t WHERE a = 1", "UPDATE t SET a = 3", "INSERT INTO t VALUES (1), (2)")
        self.check("SELECT a FROM t ORDER BY a", [ (1,), (2,), (3,) ])

    def test_not_null(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b TEXT NOT NULL)", "INSERT INTO t VALUES (NULL, 'x')")
        self.fails("INSERT INTO t (a) VALUES (1)", "NOT NULL constraint failed: t.b")
        self.fails("UPDATE t SET b = NULL", "NOT NULL constraint failed: t.b")

    def test_default(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b INTEGER DEFAULT -5, c TEXT NOT NULL DEFAULT 'it''s', d REAL DEFAULT 2)", "INSERT INTO t (a) VALUES (1)", "INSERT INTO t (a, b) VALUES (2, NULL)")
        self.check("SELECT * FROM t", [ (1, -5, "it's", 2.0), (2, None, "it's", 2.0) ])

    def test_check(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER CHECK (a > 0), b INTEGER, CHECK (b > a))", "INSERT INTO t VALUES (1, 2), (NULL, 1), (1, NULL)")
        self.fails("INSERT INTO t VALUES (0, 5)", "CHECK constraint failed: t")
        self.fails("INSERT INTO t VALUES (5, 5)", "CHECK constraint failed: t")
        self.fails("UPDATE t SET b = 0", "CHECK constraint failed: t")

    def test_constraints_any_order(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER CHECK (a < 9) DEFAULT 3 UNIQUE NOT NULL, b TEXT)", "INSERT INTO t (b) VALUES ('x')")
        self.check("SELECT a FROM t", [ (3,) ])
        self.fails("INSERT INTO t (b) VALUES ('y')", "UNIQUE constraint failed: t.a")

    def test_foreign_key(self) -> None:
        self.shop("")
        self.fails("INSERT INTO orders VALUES (14, 9)", "FOREIGN KEY constraint failed")
        self.fails("UPDATE orders SET customer = 9 WHERE id = 10", "FOREIGN KEY constraint failed")
        self.fails("DELETE FROM customer WHERE id = 1", "FOREIGN KEY constraint failed")
        self.fails("UPDATE customer SET id = 5 WHERE id = 1", "FOREIGN KEY constraint failed")
        self.run_all("UPDATE customer SET name = 'X' WHERE id = 1", "DELETE FROM orders WHERE id = 13")
        self.check("SELECT COUNT(*) FROM customer", [ (2,) ])

    def test_foreign_key_mismatch(self) -> None:
        self.run_all("CREATE TABLE p (a INTEGER)")
        if not hasattr(self.db, "db"):
            self.fails("CREATE TABLE c (x INTEGER REFERENCES p(a))", "foreign key mismatch: c")

    def test_foreign_key_self(self) -> None:
        self.run_all("CREATE TABLE n (id INTEGER PRIMARY KEY, up INTEGER REFERENCES n(id) ON DELETE CASCADE)", "INSERT INTO n VALUES (3, 1), (1, NULL), (2, 1), (4, 3), (5, NULL)")
        self.assertEqual(self.db.execute("DELETE FROM n WHERE id = 1"), 1)
        self.check("SELECT id FROM n", [ (5,) ])

    def test_drop_referenced(self) -> None:
        self.shop("")
        self.fails("DROP TABLE customer", "FOREIGN KEY constraint failed")
        self.check("SELECT COUNT(*) FROM customer", [ (2,) ])
        self.run_all("DROP TABLE item", "DROP TABLE orders", "DROP TABLE customer")

    def test_cascade(self) -> None:
        self.shop()
        self.assertEqual(self.db.execute("DELETE FROM customer WHERE id = 1"), 1)
        self.check("SELECT id FROM orders ORDER BY id", [ (12,), (13,) ])
        self.check("SELECT what FROM item", [ ("cup",) ])

    def test_cascade_blocked(self) -> None:
        self.shop()
        self.run_all("CREATE TABLE note (item INTEGER REFERENCES orders(id))", "INSERT INTO note VALUES (11)")
        self.fails("DELETE FROM customer WHERE id = 1", "FOREIGN KEY constraint failed")
        self.check("SELECT (SELECT COUNT(*) FROM customer), (SELECT COUNT(*) FROM orders), (SELECT COUNT(*) FROM item)", [ (2, 4, 3) ])

    @exempt
    def test_shift(self) -> None:
        self.run_all("CREATE TABLE t (id INTEGER PRIMARY KEY)", "INSERT INTO t VALUES (1), (2), (3)")
        self.assertEqual(self.db.execute("UPDATE t SET id = id + 1"), 3)
        self.assertEqual(self.db.execute("UPDATE t SET id = 6 - id"), 3)
        self.check("SELECT id FROM t ORDER BY id", [ (2,), (3,), (4,) ])
        self.check("SELECT id FROM t WHERE id = 4", [ (4,) ])

    def test_index(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b TEXT)", "INSERT INTO t VALUES (1, 'x'), (2, 'y'), (1, 'z'), (NULL, 'n')", "CREATE INDEX i ON t (a)")
        self.fails("CREATE INDEX i ON t (b)", "index i already exists")
        self.run_all("CREATE INDEX IF NOT EXISTS i ON t (b)")
        self.check("SELECT b FROM t WHERE a = 1", [ ("x",), ("z",) ], True)
        self.check("SELECT b FROM t WHERE a = 1.0 AND b > 'x'", [ ("z",) ])
        self.check("SELECT b FROM t WHERE a = NULL", [])
        self.run_all("UPDATE t SET a = 2 WHERE b = 'x'", "DELETE FROM t WHERE b = 'y'", "INSERT INTO t VALUES (2, 'q')")
        self.check("SELECT b FROM t WHERE a = 2", [ ("x",), ("q",) ], True)
        self.run_all("DROP INDEX i", "DROP INDEX IF EXISTS i")
        self.fails("DROP INDEX i", "no such index: i")
        self.check("SELECT b FROM t WHERE a = 2", [ ("x",), ("q",) ], True)

    def test_unique_index(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b INTEGER)", "INSERT INTO t VALUES (1, 1), (1, 2)")
        self.fails("CREATE UNIQUE INDEX i ON t (a)", "UNIQUE constraint failed: t.a")
        self.run_all("CREATE UNIQUE INDEX i ON t (a, b)")
        self.fails("INSERT INTO t VALUES (1, 2)", "UNIQUE constraint failed: t.a, t.b")
        self.run_all("DROP TABLE t", "CREATE TABLE t (a INTEGER)", "CREATE INDEX i ON t (a)")

    def test_failed_statement_keeps_index(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER UNIQUE, b TEXT)", "INSERT INTO t VALUES (1, 'x'), (2, 'y')")
        self.fails("UPDATE t SET a = CASE a WHEN 1 THEN 7 ELSE a END, b = CASE a WHEN 2 THEN 5 ELSE b END", "datatype mismatch: t.b")
        self.check("SELECT b FROM t WHERE a = 1", [ ("x",) ])
        self.check("SELECT b FROM t WHERE a = 7", [])

    def test_persistence(self) -> None:
        self.shop()
        self.run_all("CREATE UNIQUE INDEX i ON item (what)", "CREATE TABLE d (a INTEGER DEFAULT 4, b INTEGER CHECK (b <> 3))")
        self.reopen()
        self.fails("INSERT INTO item VALUES (10, 'pen')", "UNIQUE constraint failed: item.what")
        self.fails("INSERT INTO orders VALUES (10, 1)", "UNIQUE constraint failed: orders.id")
        self.fails("INSERT INTO d (b) VALUES (3)", "CHECK constraint failed: d")
        self.run_all("INSERT INTO d (b) VALUES (1)")
        self.check("SELECT a FROM d", [ (4,) ])
        self.assertEqual(self.db.execute("DELETE FROM customer"), 2)
        self.check("SELECT COUNT(*) FROM item", [ (0,) ])

    def test_old_file(self) -> None:
        old = os.path.join(os.environ.get("AGENT_TEST_OLD", "/nonexistent"), "db5.db")
        if os.path.exists(old):
            path = shutil.copy(old, os.path.join(self.tmp.name, "old.db"))
            with self.minidb.connect(path) as db:
                self.assertEqual([ tuple(row) for row in db.execute("SELECT * FROM old") ], [ (1, 1.5, "a"), (None, None, "b") ])
                db.execute("INSERT INTO old VALUES (2, 1.0, 'c')")

    def test_speed_lookup(self) -> None:
        self.run_all("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
        begin = time.monotonic()
        for start in range(0, 20000, 500):
            self.run_all("INSERT INTO t VALUES " + ", ".join(f"({n}, 'v{n}')" for n in range(start, start + 500)))
        self.assertLess(time.monotonic() - begin, 30)
        begin = time.monotonic()
        for n in range(0, 20000, 10):
            self.assertEqual(self.rows(f"SELECT v FROM t WHERE id = {n}"), [ (f"v{n}",) ])
        self.assertLess(time.monotonic() - begin, 6)

    def test_speed_index(self) -> None:
        self.run_all("CREATE TABLE t (id INTEGER, k TEXT)", "INSERT INTO t VALUES " + ", ".join(f"({n}, 'k{n % 4000}')" for n in range(20000)), "CREATE INDEX i ON t (k)")
        begin = time.monotonic()
        for n in range(1000):
            self.assertEqual(len(self.rows(f"SELECT id FROM t WHERE id >= 0 AND k = 'k{n}'")), 5)
        self.assertLess(time.monotonic() - begin, 6)
