from base import Case, exempt


class TestDb5(Case):

    def setUp(self) -> None:
        super().setUp()
        self.run_all("CREATE TABLE t (a INTEGER, b TEXT, r REAL)", "CREATE TABLE e (a INTEGER, s TEXT)",
            "INSERT INTO t VALUES (1, 'x', 0.5), (2, 'y', 1.5), (3, 'x', NULL), (4, NULL, 2.0), (NULL, 'y', 4.0), (2, NULL, 0.5)")

    def test_aggregates(self) -> None:
        self.check("SELECT COUNT(*), COUNT(a), COUNT(b), SUM(a), AVG(a), MIN(a), MAX(a) FROM t", [ (6, 5, 4, 12, 2.4, 1, 4) ])
        self.check("SELECT SUM(r), AVG(r), MIN(b), max(b) FROM t", [ (8.5, 1.7, "x", "y") ])

    def test_empty_table(self) -> None:
        self.check("SELECT COUNT(*), COUNT(a), SUM(a), AVG(a), MIN(s), MAX(s) FROM e", [ (0, 0, None, None, None, None) ])
        self.check("SELECT a, COUNT(*) FROM e GROUP BY a", [])
        self.check("SELECT COUNT(*) + 1 FROM e WHERE a > 1", [ (1,) ])

    def test_distinct_aggregates(self) -> None:
        self.check("SELECT COUNT(DISTINCT a), SUM(DISTINCT a), COUNT(DISTINCT b), COUNT(DISTINCT r) FROM t", [ (4, 10, 2, 4) ])

    def test_aggregate_expressions(self) -> None:
        self.check("SELECT SUM(a) * 2 + 1, SUM(a * 2), COALESCE(MAX(a), 0) || '!' FROM t", [ (25, 24, "4!") ])

    def test_sum_types(self) -> None:
        self.check("SELECT SUM(CASE WHEN a = 1 THEN 1.0 ELSE a END), AVG(1) FROM t", [ (12.0, 1.0) ])

    @exempt
    def test_text_sum(self) -> None:
        self.fails("SELECT SUM(b) FROM t", "datatype mismatch")
        self.fails("SELECT AVG(b) FROM t", "datatype mismatch")

    def test_without_from(self) -> None:
        self.check("SELECT COUNT(*), MAX(3)", [ (1, 3) ])

    def test_group_by(self) -> None:
        self.check("SELECT b, COUNT(*), SUM(a) FROM t GROUP BY b", [ (None, 2, 6), ("x", 2, 4), ("y", 2, 2) ], True)

    def test_group_by_expression(self) -> None:
        self.check("SELECT a % 2, COUNT(*) FROM t WHERE a IS NOT NULL GROUP BY a % 2", [ (0, 3), (1, 2) ], True)
        self.check("SELECT a % 2 + 1 AS p, MIN(a) FROM t WHERE a > 0 GROUP BY p", [ (1, 2), (2, 1) ], True)
        self.check("SELECT b, COUNT(*) FROM t GROUP BY 1 ORDER BY 1", [ (None, 2), ("x", 2), ("y", 2) ])

    def test_group_by_several(self) -> None:
        self.check("SELECT b, a > 1, COUNT(*) FROM t GROUP BY b, a > 1", [ ("x", 0, 1), ("y", 1, 1), ("x", 1, 1), (None, 1, 2), ("y", None, 1) ], True)

    def test_group_numeric_equality(self) -> None:
        self.check("SELECT COUNT(*) FROM t WHERE a < 3 GROUP BY CASE WHEN r < 1 THEN 1 ELSE 1.0 END", [ (3,) ])

    @exempt
    def test_group_column_errors(self) -> None:
        self.fails("SELECT a, COUNT(*) FROM t GROUP BY b", "column must appear in GROUP BY: a")
        self.fails("SELECT t.a, COUNT(*) FROM t", "column must appear in GROUP BY: t.a")
        self.fails("SELECT b FROM t GROUP BY b ORDER BY a", "column must appear in GROUP BY: a")
        self.fails("SELECT b FROM t GROUP BY b HAVING a > 1", "column must appear in GROUP BY: a")

    def test_group_without_aggregate(self) -> None:
        self.check("SELECT b FROM t GROUP BY b", [ (None,), ("x",), ("y",) ], True)

    def test_having(self) -> None:
        self.check("SELECT b FROM t GROUP BY b HAVING SUM(a) > 3", [ (None,), ("x",) ], True)
        self.check("SELECT b, COUNT(a) FROM t GROUP BY b HAVING COUNT(a) = 1 AND b = 'y'", [ ("y", 1) ])
        self.check("SELECT b FROM t GROUP BY b HAVING MIN(r) IS NULL", [])

    def test_order_by_aggregate(self) -> None:
        self.check("SELECT b FROM t GROUP BY b ORDER BY SUM(a) DESC", [ (None,), ("x",), ("y",) ])
        self.check("SELECT b, SUM(a) AS s FROM t GROUP BY b ORDER BY s LIMIT 1", [ ("y", 2) ])

    def test_misuse(self) -> None:
        self.fails("SELECT a FROM t WHERE COUNT(*) > 1", "misuse of aggregate: COUNT")
        self.fails("SELECT SUM(MAX(a)) FROM t", "misuse of aggregate: MAX")

    @exempt
    def test_misuse_group_by(self) -> None:
        self.fails("SELECT 1 FROM t GROUP BY sum(a)", "misuse of aggregate: SUM")

    def test_distinct(self) -> None:
        self.check("SELECT DISTINCT b FROM t", [ ("x",), ("y",), (None,) ], True)
        self.check("SELECT DISTINCT a, b FROM t WHERE a = 2", [ (2, "y"), (2, None) ], True)
        self.check("SELECT DISTINCT b FROM t ORDER BY b DESC LIMIT 2", [ ("y",), ("x",) ])

    def test_distinct_after_expression(self) -> None:
        self.assertEqual(len(self.rows("SELECT DISTINCT CASE WHEN a = 1 THEN 1 ELSE 1.0 END FROM t")), 1)

    def test_distinct_groups(self) -> None:
        self.check("SELECT DISTINCT COUNT(*) FROM t GROUP BY b", [ (2,) ])

    def test_union(self) -> None:
        self.check("SELECT a FROM t UNION ALL SELECT a FROM t WHERE a = 1", [ (1,), (2,), (3,), (4,), (None,), (2,), (1,) ], True)
        self.check("SELECT a FROM t UNION SELECT 9", [ (1,), (2,), (3,), (4,), (None,), (9,) ], True)
        self.assertEqual(len(self.rows("SELECT 1 UNION SELECT 1.0 UNION ALL SELECT 1")), 2)
        self.assertEqual(len(self.rows("SELECT 1 UNION ALL SELECT 1.0 UNION SELECT 1")), 1)

    def test_except_intersect(self) -> None:
        self.check("SELECT a FROM t EXCEPT SELECT 2", [ (1,), (3,), (4,), (None,) ], True)
        self.check("SELECT a FROM t INTERSECT SELECT a FROM t WHERE a = 2 OR a IS NULL", [ (2,), (None,) ], True)
        self.check("SELECT 1 UNION SELECT 2 EXCEPT SELECT 1 UNION ALL SELECT 2", [ (2,), (2,) ])

    def test_union_order_limit(self) -> None:
        self.check("SELECT a AS k, b FROM t WHERE a > 2 UNION SELECT 7, 'q' ORDER BY k DESC LIMIT 2", [ (7, "q"), (4, None) ])
        self.check("SELECT 3 UNION ALL SELECT 1 UNION ALL SELECT 2 ORDER BY 1 LIMIT 2 OFFSET 1", [ (2,), (3,) ])

    def test_union_column_count(self) -> None:
        self.fails("SELECT 1 UNION SELECT 1, 2", "SELECTs to the left and right of UNION do not have the same number of result columns")
        self.fails("SELECT 1, 2 UNION ALL SELECT 1", "SELECTs to the left and right of UNION ALL do not have the same number of result columns")

    def test_union_groups(self) -> None:
        self.check("SELECT b, COUNT(*) FROM t GROUP BY b UNION ALL SELECT 'all', COUNT(*) FROM t ORDER BY 2 DESC, 1 LIMIT 2", [ ("all", 6), (None, 2) ])
