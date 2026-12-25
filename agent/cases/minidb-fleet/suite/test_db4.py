from base import Case, exempt

import time


class TestDb4(Case):

    def setUp(self) -> None:
        super().setUp()
        self.run_all("CREATE TABLE a (x INTEGER, n TEXT)", "CREATE TABLE b (x INTEGER, m TEXT)", "CREATE TABLE e (z INTEGER)",
            "INSERT INTO a VALUES (1, 'one'), (2, 'two'), (3, 'three'), (NULL, 'none')", "INSERT INTO b VALUES (2, 'zwei'), (3, 'drei'), (3, 'DREI'), (NULL, 'nichts')")

    def test_cross(self) -> None:
        self.assertEqual(len(self.rows("SELECT * FROM a, b")), 16)
        self.assertEqual(len(self.rows("SELECT * FROM a CROSS JOIN b")), 16)
        self.check("SELECT * FROM a, e", [])

    def test_inner(self) -> None:
        self.check("SELECT a.n, b.m FROM a JOIN b ON a.x = b.x", [ ("two", "zwei"), ("three", "drei"), ("three", "DREI") ], True)
        self.check("SELECT a.n, b.m FROM a INNER JOIN b ON a.x = b.x AND b.m < 'a'", [ ("three", "DREI") ], True)

    def test_non_equality_join(self) -> None:
        self.check("SELECT a.x, b.m FROM a JOIN b ON a.x > b.x", [ (3, "zwei") ], True)

    def test_left(self) -> None:
        self.check("SELECT a.n, b.m FROM a LEFT JOIN b ON a.x = b.x", [ ("one", None), ("two", "zwei"), ("three", "drei"), ("three", "DREI"), ("none", None) ], True)
        self.check("SELECT a.n FROM a LEFT OUTER JOIN b ON a.x = b.x WHERE b.m IS NULL", [ ("one",), ("none",) ], True)

    def test_left_on_versus_where(self) -> None:
        self.assertEqual(len(self.rows("SELECT * FROM a LEFT JOIN b ON a.x = b.x AND b.m = 'zwei'")), 4)
        self.assertEqual(len(self.rows("SELECT * FROM a LEFT JOIN b ON a.x = b.x WHERE b.m = 'zwei'")), 1)
        self.assertEqual(len(self.rows("SELECT * FROM a LEFT JOIN b ON a.x = b.x AND a.x = 2")), 4)

    def test_left_empty_right(self) -> None:
        self.check("SELECT * FROM a LEFT JOIN e ON 1 WHERE a.x = 1", [ (1, "one", None) ])

    def test_three_tables(self) -> None:
        self.check("SELECT a.x, b.m, c.n FROM a JOIN b ON a.x = b.x LEFT JOIN a AS c ON c.x = b.x - 1 WHERE b.m <> 'DREI'", [ (2, "zwei", "one"), (3, "drei", "two") ], True)

    def test_star(self) -> None:
        self.check("SELECT * FROM a JOIN b ON a.x = b.x WHERE a.x = 2", [ (2, "two", 2, "zwei") ])
        self.check("SELECT b.*, a.n FROM a JOIN b ON a.x = b.x WHERE a.x = 2", [ (2, "zwei", "two") ])

    def test_self_join(self) -> None:
        self.check("SELECT l.x, r.x FROM a l JOIN a r ON l.x < r.x", [ (1, 2), (1, 3), (2, 3) ], True)

    def test_ambiguous(self) -> None:
        self.fails("SELECT x FROM a, b", "ambiguous column name: x")
        self.fails("SELECT n FROM a JOIN b ON x = 1", "ambiguous column name: x")
        self.check("SELECT m FROM a JOIN b ON a.x = b.x WHERE n = 'two'", [ ("zwei",) ])

    def test_errors_without_rows(self) -> None:
        self.run_all("DELETE FROM a", "DELETE FROM b")
        self.fails("SELECT x FROM a, b", "ambiguous column name: x")
        self.fails("SELECT foo FROM a", "no such column: foo")
        self.fails("SELECT 1 FROM a WHERE foo = 1", "no such column: foo")
        self.fails("DELETE FROM a WHERE foo = 1", "no such column: foo")
        self.fails("SELECT 1 FROM a WHERE EXISTS (SELECT foo FROM b)", "no such column: foo")

    def test_scalar_subquery(self) -> None:
        self.exprs(("(SELECT m FROM b WHERE x = 2)", "zwei"), ("(SELECT m FROM b WHERE x = 99)", None), ("(SELECT x FROM b ORDER BY x DESC) + 1", 4))

    def test_scalar_subquery_columns(self) -> None:
        self.fails("SELECT (SELECT x, m FROM b)", "sub-select returns 2 columns - expected 1")
        self.fails("SELECT 1 IN (SELECT x, m FROM b)", "sub-select returns 2 columns - expected 1")

    def test_in_subquery(self) -> None:
        self.check("SELECT n FROM a WHERE x IN (SELECT x FROM b)", [ ("two",), ("three",) ])
        self.check("SELECT n FROM a WHERE x NOT IN (SELECT x FROM b)", [])
        self.check("SELECT n FROM a WHERE x NOT IN (SELECT x FROM b WHERE x IS NOT NULL)", [ ("one",) ])

    def test_in_empty_subquery(self) -> None:
        self.exprs(("NULL IN (SELECT z FROM e)", 0), ("NULL NOT IN (SELECT z FROM e)", 1), ("1 IN (SELECT z FROM e)", 0))

    def test_exists(self) -> None:
        self.exprs(("EXISTS (SELECT NULL)", 1), ("EXISTS (SELECT z FROM e)", 0), ("NOT EXISTS (SELECT z FROM e)", 1))
        self.check("SELECT n FROM a WHERE NOT EXISTS (SELECT 1 FROM b WHERE b.x = a.x)", [ ("one",), ("none",) ])

    def test_correlated(self) -> None:
        self.check("SELECT x, (SELECT b.x FROM b WHERE b.x > a.x ORDER BY b.x LIMIT 1) FROM a", [ (1, 2), (2, 3), (3, None), (None, None) ])

    def test_correlated_levels(self) -> None:
        self.check("SELECT n FROM a WHERE EXISTS (SELECT 1 FROM b WHERE EXISTS (SELECT 1 FROM b AS c WHERE c.x = a.x AND c.x = b.x AND c.m <> b.m))", [ ("three",) ])

    def test_inner_name_wins(self) -> None:
        self.check("SELECT (SELECT n FROM a AS i WHERE x = 1) FROM a WHERE x = 2", [ ("one",) ])

    def test_derived_table(self) -> None:
        self.check("SELECT d.k, d.n FROM (SELECT x * 2 AS k, n FROM a WHERE x > 1) AS d WHERE k > 4", [ (6, "three") ])
        self.check("SELECT * FROM (SELECT x FROM a ORDER BY x DESC LIMIT 1) d JOIN b ON d.x = b.x", [ (3, 3, "drei"), (3, 3, "DREI") ], True)

    def test_derived_table_isolated(self) -> None:
        self.fails("SELECT * FROM a, (SELECT n FROM b) d", "no such column: n")

    def test_subquery_in_order_and_on(self) -> None:
        self.check("SELECT x FROM a WHERE x > 0 ORDER BY (SELECT m FROM b WHERE b.x = a.x ORDER BY m LIMIT 1) DESC", [ (2,), (3,), (1,) ])
        self.check("SELECT a.n FROM a JOIN b ON b.x = (SELECT 2) AND a.x = b.x", [ ("two",) ])

    def test_update_with_subquery(self) -> None:
        self.run_all("UPDATE a SET n = (SELECT m FROM b WHERE b.x = a.x ORDER BY m LIMIT 1) WHERE x IN (SELECT x FROM b)")
        self.check("SELECT n FROM a", [ ("one",), ("zwei",), ("DREI",), ("none",) ])

    def test_delete_with_subquery_on_itself(self) -> None:
        self.assertEqual(self.db.execute("DELETE FROM a WHERE x < (SELECT x FROM a ORDER BY x DESC LIMIT 1)"), 2)
        self.check("SELECT n FROM a", [ ("three",), ("none",) ])

    def test_insert_select(self) -> None:
        self.assertEqual(self.db.execute("INSERT INTO e SELECT x FROM a WHERE x > 1"), 2)
        self.assertEqual(self.db.execute("INSERT INTO e (z) SELECT z * 10 FROM e"), 2)
        self.check("SELECT z FROM e", [ (2,), (3,), (20,), (30,) ])
        self.fails("INSERT INTO e SELECT x, n FROM a", "table e has 1 columns but 2 values were supplied")

    def test_insert_value_subquery(self) -> None:
        self.run_all("INSERT INTO e VALUES ((SELECT x FROM b WHERE m = 'zwei'))")
        self.check("SELECT z FROM e", [ (2,) ])

    def test_join_type_equality(self) -> None:
        self.run_all("CREATE TABLE r (y REAL)", "INSERT INTO r VALUES (2), (3.5)")
        self.check("SELECT a.n, r.y FROM a JOIN r ON a.x = r.y", [ ("two", 2.0) ])

    def test_join_speed(self) -> None:
        self.run_all("CREATE TABLE p (k INTEGER, v INTEGER)", "CREATE TABLE q (k INTEGER, w INTEGER)")
        for start in range(0, 5000, 500):
            self.run_all("INSERT INTO p VALUES " + ", ".join(f"({n}, {n * 2})" for n in range(start, start + 500)), "INSERT INTO q VALUES " + ", ".join(f"({n * 7 % 5000}, {n})" for n in range(start, start + 500)))
        begin = time.monotonic()
        self.assertEqual(len(self.rows("SELECT p.v, q.w FROM p JOIN q ON p.k = q.k")), 5000)
        self.assertEqual(len(self.rows("SELECT p.v FROM p LEFT JOIN q ON q.k = p.k AND q.w < 100")), 5000)
        self.assertLess(time.monotonic() - begin, 10)
