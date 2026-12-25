from base import Case, exempt


class TestDb3(Case):

    def setUp(self) -> None:
        super().setUp()
        self.run_all("CREATE TABLE t (id INTEGER, n INTEGER, r REAL, s TEXT)",
            "INSERT INTO t VALUES (1, 10, 1.5, 'b'), (2, NULL, 2.5, 'B'), (3, 30, NULL, NULL), (4, 10, -1.0, 'a'), (5, 0, 0.0, '')")

    def ids(self, tail: str, expected: list) -> None:
        self.check(f"SELECT id FROM t {tail}", [ (n,) for n in expected ])

    def test_where(self) -> None:
        self.ids("WHERE n = 10", [ 1, 4 ])
        self.ids("WHERE n > 5 AND r IS NOT NULL", [ 1, 4 ])
        self.ids("WHERE n", [ 1, 3, 4 ])
        self.ids("WHERE NULL", [])
        self.ids("WHERE NOT n = 10", [ 3, 5 ])

    def test_where_column_not_selected(self) -> None:
        self.check("SELECT s FROM t WHERE t.r < 0", [ ("a",) ])

    def test_where_unknown_column(self) -> None:
        self.fails("SELECT id FROM t WHERE Foo = 1", "no such column: Foo")

    def test_update(self) -> None:
        self.assertEqual(self.db.execute("UPDATE t SET n = n + 1, s = 'x' WHERE id < 3"), 2)
        self.check("SELECT n, s FROM t WHERE id < 4", [ (11, "x"), (None, "x"), (30, None) ])

    def test_update_all_and_none(self) -> None:
        self.assertEqual(self.db.execute("UPDATE t SET n = 1"), 5)
        self.assertEqual(self.db.execute("UPDATE t SET n = 1"), 5)
        self.assertEqual(self.db.execute("UPDATE t SET n = 2 WHERE id = 99"), 0)

    def test_update_swap(self) -> None:
        self.run_all("UPDATE t SET id = n, n = id WHERE id = 1")
        self.assertIn((10, 1), self.rows("SELECT id, n FROM t"))

    def test_update_conversion(self) -> None:
        self.run_all("UPDATE t SET r = 7 WHERE id = 1")
        self.check("SELECT r FROM t WHERE id = 1", [ (7.0,) ])

    def test_update_atomic(self) -> None:
        self.fails("UPDATE t SET n = CASE WHEN id = 4 THEN 'x' ELSE 99 END", "datatype mismatch: t.n")
        self.check("SELECT n FROM t", [ (10,), (None,), (30,), (10,), (0,) ])

    def test_update_errors(self) -> None:
        self.fails("UPDATE t SET foo = 1", "no such column: foo")
        self.fails("UPDATE u SET foo = 1", "no such table: u")

    def test_delete(self) -> None:
        self.assertEqual(self.db.execute("DELETE FROM t WHERE n = 10"), 2)
        self.ids("", [ 2, 3, 5 ])
        self.assertEqual(self.db.execute("DELETE FROM t"), 3)
        self.ids("", [])

    def test_changes_persist(self) -> None:
        self.run_all("UPDATE t SET s = 'new' WHERE id = 2", "DELETE FROM t WHERE id = 3")
        self.reopen()
        self.check("SELECT id, s FROM t", [ (1, "b"), (2, "new"), (4, "a"), (5, "") ])

    def test_in(self) -> None:
        self.exprs(("1 IN (1, 2)", 1), ("3 IN (1, 2)", 0), ("3 IN (1, NULL)", None), ("1 IN (NULL, 1)", 1), ("NULL IN (1)", None), ("'a' IN ('A', 'b')", 0), ("1 IN (1.0)", 1))

    def test_not_in(self) -> None:
        self.exprs(("1 NOT IN (2, 3)", 1), ("1 NOT IN (2, NULL)", None), ("1 NOT IN (1, NULL)", 0), ("NULL NOT IN (1)", None))
        self.ids("WHERE n NOT IN (10, 0)", [ 3 ])

    def test_between(self) -> None:
        self.exprs(("2 BETWEEN 1 AND 3", 1), ("1 BETWEEN 1 AND 1", 1), ("0 BETWEEN 1 AND 3", 0), ("2 BETWEEN 3 AND 1", 0), ("2 NOT BETWEEN 1 AND 3", 0), ("0 BETWEEN 1 AND NULL", 0), ("2 BETWEEN 1 AND NULL", None),
            ("5 NOT BETWEEN NULL AND 3", 1), ("NULL BETWEEN 1 AND 2", None), ("2 BETWEEN 1 AND 3 AND 0", 0))

    def test_like(self) -> None:
        self.exprs(("'Hello' LIKE 'h%O'", 1), ("'Hello' LIKE 'ell'", 0), ("'Hello' LIKE '%ell%'", 1), ("'abc' LIKE 'a_c'", 1), ("'abc' LIKE 'a.c'", 0), ("'a' LIKE 'a%'", 1), ("'' LIKE '%'", 1), ("'' LIKE '_'", 0), ("NULL LIKE 'a'", None),
            ("'a' LIKE NULL", None), ("'x' NOT LIKE 'y'", 1), ("'(a' LIKE '(_'", 1), ("'a*c' LIKE 'a*c'", 1), ("'a[b]' LIKE 'a[b]'", 1))

    def test_like_line_breaks(self) -> None:
        self.exprs(("'a\nb' LIKE 'a%b'", 1), ("'a\nb' LIKE 'a_b'", 1), ("'ab\n' LIKE 'ab'", 0))

    def test_like_non_ascii(self) -> None:
        self.exprs(("'Ä' LIKE 'ä'", 0), ("'ä' LIKE 'ä'", 1))

    def test_case_searched(self) -> None:
        self.exprs(("CASE WHEN 0 THEN 'a' WHEN 1 THEN 'b' WHEN 1 THEN 'c' END", "b"), ("CASE WHEN NULL THEN 1 END", None), ("CASE WHEN 0 THEN 1 ELSE 2 END", 2))

    def test_case_simple(self) -> None:
        self.exprs(("CASE 2 WHEN 1 THEN 'a' WHEN 2 THEN 'b' ELSE 'c' END", "b"), ("CASE NULL WHEN NULL THEN 1 ELSE 2 END", 2), ("CASE 1 WHEN 3 THEN 1 END", None), ("CASE 1 WHEN 1.0 THEN 'x' END || 'y'", "xy"))

    def test_precedence(self) -> None:
        self.exprs(("NOT 1 IN (2)", 1), ("1 + 1 IN (2)", 1), ("'a' || 'b' LIKE 'ab'", 1), ("1 IN (1) = 1", 1), ("0 = 1 IN (0)", 1), ("NOT 'a' LIKE 'b'", 1))

    def test_order_nulls(self) -> None:
        self.ids("ORDER BY n, id", [ 2, 5, 1, 4, 3 ])
        self.ids("ORDER BY n DESC, id", [ 3, 1, 4, 5, 2 ])

    def test_order_text(self) -> None:
        self.ids("ORDER BY s DESC", [ 1, 4, 2, 5, 3 ])

    @exempt
    def test_order_stable(self) -> None:
        self.ids("ORDER BY n = 10 DESC", [ 1, 4, 3, 5, 2 ])

    def test_order_expression(self) -> None:
        self.ids("ORDER BY COALESCE(r, 100) * -1", [ 3, 2, 1, 5, 4 ])

    def test_order_number_and_alias(self) -> None:
        self.check("SELECT id, -id AS k FROM t ORDER BY k LIMIT 2", [ (5, -5), (4, -4) ])
        self.check("SELECT s, id FROM t ORDER BY 2 DESC LIMIT 1", [ ("", 5) ])

    def test_order_alias_wins(self) -> None:
        self.check("SELECT -id AS id FROM t ORDER BY id LIMIT 1", [ (-5,) ])

    def test_order_out_of_range(self) -> None:
        self.fails("SELECT id FROM t ORDER BY 2", "ORDER BY term out of range")
        self.fails("SELECT id FROM t ORDER BY 0", "ORDER BY term out of range")

    def test_limit(self) -> None:
        self.ids("ORDER BY id LIMIT 2", [ 1, 2 ])
        self.ids("ORDER BY id LIMIT 2 OFFSET 3", [ 4, 5 ])
        self.ids("ORDER BY id LIMIT 1+1 OFFSET 9", [])
        self.ids("ORDER BY id LIMIT 0", [])
        self.ids("ORDER BY id LIMIT -1 OFFSET 3", [ 4, 5 ])
        self.ids("ORDER BY id LIMIT 1 OFFSET -5", [ 1 ])

    def test_limit_without_order(self) -> None:
        self.ids("WHERE id > 1 LIMIT 2", [ 2, 3 ])

    def test_mixed_sort(self) -> None:
        self.check("SELECT CASE id WHEN 1 THEN 'x' WHEN 2 THEN 5 WHEN 3 THEN 1.5 WHEN 4 THEN NULL ELSE 'X' END AS v FROM t ORDER BY v", [ (None,), (1.5,), (5,), ("X",), ("x",) ])
