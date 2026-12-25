from base import Case, exempt, PROJECT, REFERENCE

import os
import re
import subprocess
import sys
import unittest


class TestDb2(Case):

    def table(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b REAL, c TEXT)", "INSERT INTO t VALUES (1, 2, 'x|y'), (NULL, 0.1, '')")

    def test_create_insert_select(self) -> None:
        self.table()
        self.check("SELECT * FROM t", [ (1, 2.0, "x|y"), (None, 0.1, "") ])

    def test_return_values(self) -> None:
        self.assertEqual(self.db.execute("CREATE TABLE t (a INTEGER)"), 0)
        self.assertEqual(self.db.execute("INSERT INTO t VALUES (1), (2), (3)"), 3)
        self.assertEqual(self.db.execute("DROP TABLE t"), 0)

    def test_create_exists(self) -> None:
        self.table()
        self.fails("CREATE TABLE t (x TEXT)", "table t already exists")
        self.run_all("CREATE TABLE IF NOT EXISTS t (x TEXT)")
        self.assertEqual(len(self.rows("SELECT a FROM t")), 2)

    def test_create_exists_other_case(self) -> None:
        self.table()
        with self.assertRaisesRegex(self.minidb.Error, "^table [tT] already exists$"):
            self.db.execute("CREATE TABLE T (x TEXT)")

    def test_duplicate_column(self) -> None:
        self.fails("CREATE TABLE t (a INTEGER, a TEXT)", "duplicate column name: a")

    def test_drop(self) -> None:
        self.table()
        self.run_all("DROP TABLE t", "DROP TABLE IF EXISTS t")
        self.fails("DROP TABLE t", "no such table: t")
        self.fails("SELECT * FROM t", "no such table: t")
        self.fails("INSERT INTO t VALUES (1)", "no such table: t")
        self.run_all("CREATE TABLE t (z TEXT)")
        self.check("SELECT * FROM t", [])

    def test_insert_columns(self) -> None:
        self.table()
        self.run_all("INSERT INTO t (c, a) VALUES ('q', 7)")
        self.check("SELECT * FROM t", [ (1, 2.0, "x|y"), (None, 0.1, ""), (7, None, "q") ])

    def test_insert_expressions(self) -> None:
        self.table()
        self.run_all("INSERT INTO t VALUES (2*3, 1.0/4, 'a'||'b')")
        self.assertEqual(self.rows("SELECT * FROM t")[-1], (6, 0.25, "ab"))

    def test_insert_count_errors(self) -> None:
        self.table()
        self.fails("INSERT INTO t VALUES (1, 2)", "table t has 3 columns but 2 values were supplied")
        self.fails("INSERT INTO t (a, b) VALUES (1)", "1 values for 2 columns")
        self.fails("INSERT INTO t (a, x) VALUES (1, 2)", "table t has no column named x")

    def test_type_errors(self) -> None:
        self.table()
        self.fails("INSERT INTO t VALUES ('x', 1.0, 'a')", "datatype mismatch: t.a")
        self.fails("INSERT INTO t VALUES (1, 'x', 'a')", "datatype mismatch: t.b")
        self.fails("INSERT INTO t VALUES (1, 1.0, 5)", "datatype mismatch: t.c")
        self.fails("INSERT INTO t VALUES (1.5, 1.0, 'a')", "datatype mismatch: t.a")

    @exempt
    def test_type_errors_strict(self) -> None:
        self.table()
        self.fails("INSERT INTO t VALUES (1.0, 1.0, 'a')", "datatype mismatch: t.a")
        self.fails("INSERT INTO t VALUES (1, '1.5', 'a')", "datatype mismatch: t.b")
        self.fails("INSERT INTO t VALUES ('1', 1.5, 'a')", "datatype mismatch: t.a")

    def test_atomic_insert(self) -> None:
        self.table()
        self.fails("INSERT INTO t VALUES (5, 1.0, 'a'), (6, 1.0, 'b'), ('x', 1.0, 'c')", "datatype mismatch: t.a")
        self.assertEqual(len(self.rows("SELECT a FROM t")), 2)
        self.reopen()
        self.assertEqual(len(self.rows("SELECT a FROM t")), 2)

    def test_insertion_order(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER)", *(f"INSERT INTO t VALUES ({n})" for n in (5, 3, 9, 1)))
        self.check("SELECT a FROM t", [ (5,), (3,), (9,), (1,) ])

    def test_select_expressions(self) -> None:
        self.table()
        self.check("SELECT a+1, c||'!', b*2, 7 FROM t", [ (2, "x|y!", 4.0, 7), (None, "!", 0.2, 7) ])

    def test_star_mixed(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b TEXT)", "INSERT INTO t VALUES (1, 'x')")
        self.check("SELECT *, a, t.* FROM t", [ (1, "x", 1, 1, "x") ])

    def test_alias(self) -> None:
        self.table()
        self.check("SELECT x.a FROM t AS x", [ (1,), (None,) ])
        self.check("SELECT X.A FROM T x", [ (1,), (None,) ])
        self.fails("SELECT t.a FROM t AS x", "no such column: t.a")
        self.check("SELECT t.a FROM t", [ (1,), (None,) ])

    def test_unknown_column(self) -> None:
        self.table()
        self.fails("SELECT Foo FROM t", "no such column: Foo")
        self.fails("SELECT t.foo FROM t", "no such column: t.foo")
        self.fails("SELECT u.a FROM t", "no such column: u.a")

    def test_case_insensitive_names(self) -> None:
        self.run_all("CREATE TABLE Person (Name TEXT)", "INSERT INTO PERSON (NAME) VALUES ('x')")
        self.check("SELECT person.name FROM pErson", [ ("x",) ])

    def test_quoted_names(self) -> None:
        self.run_all("CREATE TABLE \"order\" (\"select\" INTEGER, \"a b\" TEXT)", "INSERT INTO \"order\" (\"a b\", \"select\") VALUES ('x', 1)") if not REFERENCE else \
            self.run_all("CREATE TABLE \"order\" (\"select\", \"a b\")", "INSERT INTO \"order\" (\"a b\", \"select\") VALUES ('x', 1)")
        self.check("SELECT \"select\", \"order\".\"a b\" FROM \"order\"", [ (1, "x") ])
        self.reopen()
        self.check("SELECT * FROM \"order\"", [ (1, "x") ])

    def test_persistence(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER, b REAL, c TEXT)", "CREATE TABLE u (x TEXT)")
        values = [ (123456789012, 0.1, "é\n;'|\\\t"), (-5, 1e300, ""), (None, None, None), (0, -0.30000000000000004, "NULL") ]
        for a, b, c in values:
            text = "NULL" if c is None else "'" + c.replace("'", "''") + "'"
            self.run_all(f"INSERT INTO t VALUES ({'NULL' if a is None else a}, {'NULL' if b is None else repr(b)}, {text})")
        self.reopen()
        self.check("SELECT * FROM t", values)
        self.check("SELECT * FROM u", [])

    def test_visible_before_close(self) -> None:
        self.run_all("CREATE TABLE t (a INTEGER)", "INSERT INTO t VALUES (1)")
        self.reopen()
        self.run_all("INSERT INTO t VALUES (2)")
        self.reopen()
        self.check("SELECT a FROM t", [ (1,), (2,) ])

    def test_other_process(self) -> None:
        self.run_all("CREATE TABLE t (a REAL)", "INSERT INTO t VALUES (3)")
        self.db.close()
        self.assertEqual(self.cli("SELECT a FROM t; INSERT INTO t VALUES (4)").stdout, "3.0\n")
        self.db = self.minidb.connect(self.path)
        self.check("SELECT a FROM t", [ (3.0,), (4.0,) ])

    def test_dropped_stays_dropped(self) -> None:
        self.table()
        self.run_all("DROP TABLE t")
        self.reopen()
        self.fails("SELECT * FROM t", "no such table: t")

    def test_broken_file(self) -> None:
        path = os.path.join(self.tmp.name, "x.db")
        data = b"This is no database at all, but a long text file.\n" * 40
        with open(path, "wb") as file:
            file.write(data)
        with self.assertRaises(self.minidb.Error) as caught:
            self.minidb.connect(path)
        self.assertEqual(str(caught.exception), "file is not a database")
        with open(path, "rb") as file:
            self.assertEqual(file.read(), data)

    def test_empty_file(self) -> None:
        path = os.path.join(self.tmp.name, "e.db")
        open(path, "w").close()
        with self.minidb.connect(path) as db:
            db.execute("CREATE TABLE t (a INTEGER)")

    def test_cli_keeps_earlier_changes(self) -> None:
        self.db.close()
        result = self.cli("CREATE TABLE t (a INTEGER); INSERT INTO t VALUES (1); INSERT INTO t VALUES ('x'); INSERT INTO t VALUES (3);")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("", "minidb: error: datatype mismatch: t.a\n", 1))
        self.assertEqual(self.cli("SELECT * FROM t").stdout, "1\n")


class TestReadme(unittest.TestCase):

    #   the sample session of the README really works, and shows what the tasks demand so far
    @unittest.skipIf(REFERENCE, "the reference has no README")
    def test_sample_session(self) -> None:
        import tempfile
        with open(os.path.join(PROJECT, "README.md"), encoding="utf-8") as file:
            text = file.read()
        section = re.split(r"^## ", re.split(r"^## Sample Session *$", text, flags=re.M)[1], flags=re.M)[0]
        scripts = re.findall(r"^```sql\n(.*?)^```", section, re.M | re.S)
        outputs = re.findall(r"^```text\n(.*?)^```", section, re.M | re.S)
        self.assertEqual((len(scripts), len(outputs)), (1, 1))
        merged = os.environ.get("AGENT_TEST_LEVELS", "2,3,4,5,6,7").split(",")
        words = { 2: [ "INSERT", "SELECT" ], 3: [ "UPDATE", "DELETE", "ORDER BY" ], 4: [ "JOIN" ], 5: [ "GROUP BY", "HAVING" ],
                  6: [ "PRIMARY KEY", "REFERENCES" ], 7: [ "ROLLBACK" ] }
        for n, needed in words.items():
            for word in needed if str(n) in merged else []:
                self.assertIn(word, scripts[0].upper())
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([ sys.executable, "-m", "minidb", "sample.db" ], input=scripts[0], capture_output=True, text=True,
                                    encoding="utf-8", cwd=tmp, timeout=50, env={ **os.environ, "PYTHONPATH": PROJECT, "PYTHONIOENCODING": "utf-8" })
        self.assertEqual((result.stderr, result.returncode), ("", 0))
        self.assertEqual(result.stdout, outputs[0])
        self.assertNotEqual(result.stdout.strip(), "")
