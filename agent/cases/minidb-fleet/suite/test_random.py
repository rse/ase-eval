"""Random statements with fixed seeds, whose results are compared with SQLite. One class per
task level, so an error can be attributed to the task which introduced the feature."""

from base import Case

import os
import random

import oracle


class Queries:
    """A generator of random SQL within the limits where MiniDB and SQLite agree."""

    def __init__(self, seed: int, level: int) -> None:
        self.r     = random.Random(seed)
        self.level = level

    def literal(self, kind: str) -> str:
        if self.r.random() < 0.12:
            return "NULL"
        if kind == "b":
            return self.r.choice("01")
        if kind == "n":
            return self.r.choice([ str(self.r.randint(-5, 9)), str(self.r.randint(-8, 16) / 4) ]).replace("-", "- ")
        return "'" + self.r.choice([ "", "a", "b", "ab", "B", "Ab c", "it''s", "%", "x_y", "ba" ]) + "'"

    def expr(self, kind: str, cols: dict, depth: int) -> str:
        r = self.r
        if depth <= 0 or r.random() < 0.2:
            names = cols.get(kind, [])
            return r.choice(names) if names and r.random() < 0.75 else self.literal(kind)
        sub = lambda k: self.expr(k, cols, depth - 1)
        if kind == "s":
            return r.choice([
                lambda: f"({sub('s')} || {sub('s')})", lambda: f"UPPER({sub('s')})", lambda: f"LOWER({sub('s')})",
                lambda: f"SUBSTR({sub('s')}, {r.randint(1, 3)}, {r.randint(0, 3)})", lambda: f"COALESCE({sub('s')}, {sub('s')})",
                *([ lambda: f"CASE WHEN {sub('b')} THEN {sub('s')} ELSE {sub('s')} END" ] if self.level >= 3 else [])
            ])()
        if kind == "n":
            return r.choice([
                lambda: f"({sub('n')} {r.choice('+-*')} {sub('n')})", lambda: f"({sub('n')} / {sub('n')})", lambda: f"ABS({sub('n')})",
                lambda: f"(- {sub('n')})", lambda: f"LENGTH({sub('s')})", lambda: f"COALESCE({sub('n')}, {sub('n')})", lambda: f"({sub('b')} + 1)",
                *([ lambda: f"CASE {sub('n')} WHEN {sub('n')} THEN {sub('n')} WHEN {sub('n')} THEN {sub('n')} END" ] if self.level >= 3 else [])
            ])()
        same = r.choice("nns")
        return r.choice([
            lambda: f"({sub(same)} {r.choice([ '=', '<>', '!=', '<', '<=', '>', '>=' ])} {sub(same)})",
            lambda: f"({sub('b')} AND {sub('b')})", lambda: f"({sub('b')} OR {sub('b')})", lambda: f"(NOT {sub('b')})",
            lambda: f"({sub(same)} IS {r.choice([ '', 'NOT ' ])}NULL)",
            *([ lambda: f"({sub(same)} {r.choice([ '', 'NOT ' ])}IN ({sub(same)}, {sub(same)}, {sub(same)}))",
                lambda: f"({sub(same)} {r.choice([ '', 'NOT ' ])}BETWEEN {sub(same)} AND {sub(same)})",
                lambda: f"({sub('s')} {r.choice([ '', 'NOT ' ])}LIKE {self.literal('s')})" ] if self.level >= 3 else [])
        ])()


COLS = lambda a: { "n": [ f"{a}.i", f"{a}.k", f"{a}.r" ], "s": [ f"{a}.s", f"{a}.u" ], "b": [ f"({a}.i > 2)" ] }


class RandomCase(Case):

    def both(self, sql: str) -> tuple:
        results = []
        for db, error in ((self.db, self.minidb.Error), (self.ref, oracle.Error)):
            try:
                results.append(db.execute(sql))
            except error as err:
                results.append(f"error: {err}")
        return tuple(results)

    def same(self, sql: str, ordered: bool = False, types: bool = True) -> None:
        mine, real = self.both(sql)
        if isinstance(mine, list) and isinstance(real, list):

            #   ignore the rounding of sums and the sign of a zero
            number = lambda v: float(f"{v:.9g}") if abs(v) > 1e-9 else 0.0
            norm = lambda rows: [ tuple((type(v).__name__ if types or isinstance(v, str) else "", number(v) if isinstance(v, float) or not types and isinstance(v, int) else v) for v in row) for row in rows ]
            mine, real = norm(mine), norm(real)
            if not ordered:
                mine, real = sorted(mine, key=repr), sorted(real, key=repr)
        self.assertEqual(mine, real, sql)

    def fill(self, seed: int) -> Queries:
        self.ref = oracle.connect(os.path.join(self.tmp.name, "ref.db"))
        self.addCleanup(self.ref.close)
        q = Queries(seed, 2)
        for name in ("p", "q"):
            self.same(f"CREATE TABLE {name} (i INTEGER, k INTEGER, r REAL, s TEXT, u TEXT)")
            for _ in range(4):
                rows = [ f"({self.integer(q)}, {self.integer(q)}, {q.literal('n')}, {q.literal('s')}, {q.literal('s')})" for _ in range(6) ]
                self.same(f"INSERT INTO {name} VALUES {', '.join(rows)}")
        return q

    def integer(self, q: Queries) -> str:
        return "NULL" if q.r.random() < 0.12 else str(q.r.randint(-3, 7))


class TestDb1Random(RandomCase):

    def test_random_expressions(self) -> None:
        self.ref = oracle.connect(os.path.join(self.tmp.name, "ref.db"))
        self.addCleanup(self.ref.close)
        q = Queries(1, 1)
        for _ in range(1500):
            self.same("SELECT " + ", ".join(q.expr(q.r.choice("nsb"), {}, 4) for _ in range(2)))


class TestDb2Random(RandomCase):

    def test_random_selects(self) -> None:
        q = self.fill(2)
        for _ in range(300):
            self.same("SELECT " + ", ".join(q.expr(q.r.choice("nsb"), COLS("p"), 3) for _ in range(3)) + " FROM p", True)


class TestDb3Random(RandomCase):

    def test_random_filters(self) -> None:
        q = self.fill(3)
        q.level = 3
        for _ in range(400):
            #   within a function, as SQLite folds a term like "x AND 0" into the number of a column
            keys = ", ".join(f"COALESCE({q.expr(q.r.choice('nsb'), COLS('p'), 2)}, NULL)" + q.r.choice([ "", " DESC", " ASC" ]) for _ in range(2))
            full = "i, k, r, s, u"
            self.same(f"SELECT {full} FROM p WHERE {q.expr('b', COLS('p'), 4)} ORDER BY {keys}, {full}" + q.r.choice([ "", " LIMIT 5", " LIMIT 4 OFFSET 3" ]), True)

    def test_random_changes(self) -> None:
        q = self.fill(33)
        q.level = 3
        for n in range(150):
            where = q.expr("b", COLS("p"), 3)
            self.same(f"UPDATE p SET s = {q.expr('s', COLS('p'), 2)}, r = {q.expr('n', COLS('p'), 1)}, i = k, k = i WHERE {where}" if n % 5 else
                f"DELETE FROM p WHERE {where} AND i = {q.r.randint(-3, 7)}")
            self.same("INSERT INTO p VALUES " + f"({self.integer(q)}, {self.integer(q)}, {q.literal('n')}, {q.literal('s')}, {q.literal('s')})")
            self.same("SELECT * FROM p", True)


class TestDb4Random(RandomCase):

    def test_random_joins(self) -> None:
        q = self.fill(4)
        q.level = 3
        both = { kind: COLS("a")[kind] + COLS("b")[kind] for kind in "nsb" }
        for _ in range(250):
            join = q.r.choice([ "JOIN", "LEFT JOIN", "INNER JOIN" ])
            on   = q.r.choice([ "a.i = b.k", "a.s = b.u AND a.i > b.i", "b.i = a.i", q.expr("b", both, 2) ])
            self.same(f"SELECT a.i, a.s, b.k, b.u, {q.expr('n', both, 2)} FROM p AS a {join} q b ON {on} WHERE {q.expr('b', both, 2)}")

    def test_random_subqueries(self) -> None:
        q = self.fill(44)
        q.level = 3
        both = { kind: COLS("p")[kind] + COLS("b")[kind] for kind in "nsb" }
        for _ in range(200):
            inner = q.expr("b", both, 2)
            cond  = q.r.choice([ f"p.i {q.r.choice([ '', 'NOT ' ])}IN (SELECT b.k FROM q b WHERE {inner})", f"{q.r.choice([ '', 'NOT ' ])}EXISTS (SELECT 1 FROM q AS b WHERE {inner})",
                f"p.i > (SELECT b.i FROM q b WHERE {inner} ORDER BY b.i, b.k LIMIT 1)" ])
            self.same(f"SELECT p.i, p.s, (SELECT b.s FROM q b WHERE b.i = p.i AND {inner} ORDER BY b.s LIMIT 1) FROM p WHERE {cond}")


class TestDb5Random(RandomCase):

    def test_random_groups(self) -> None:
        q = self.fill(5)
        q.level = 3
        agg = lambda: q.r.choice([ "COUNT(*)", f"COUNT({q.expr('s', COLS('p'), 1)})", f"SUM({q.expr('n', COLS('p'), 1)})", f"AVG({q.expr('n', COLS('p'), 1)})", f"MIN({q.expr('s', COLS('p'), 1)})",
            f"MAX({q.expr('n', COLS('p'), 1)})", "COUNT(DISTINCT p.s)", "SUM(DISTINCT p.i)" ])
        for _ in range(250):
            term = q.r.choice([ "p.i", "p.s", "p.i > 2", "p.i, p.s", "UPPER(p.u)" ])
            self.same(f"SELECT {term}, {agg()}, {agg()} FROM p WHERE {q.expr('b', COLS('p'), 2)} GROUP BY {term}" + q.r.choice([ "", " HAVING COUNT(*) > 1", " HAVING MAX(p.i) > 3" ]), types=False)

    def test_random_sets(self) -> None:
        q = self.fill(55)
        q.level = 3
        part = lambda name: f"SELECT {q.r.choice([ '', 'DISTINCT ' ])}{q.r.choice([ 'i, s', 'k, u', 'i, u' ])} FROM {name} WHERE {q.expr('b', { 'n': [ 'i', 'k' ], 's': [ 's', 'u' ], 'b': [ '(i > 2)' ] }, 2)}"
        for _ in range(200):
            ops = [ q.r.choice([ "UNION", "UNION ALL", "EXCEPT", "INTERSECT" ]) for _ in range(2) ]
            self.same(f"{part('p')} {ops[0]} {part('q')} {ops[1]} {part('p')} ORDER BY 1, 2", True)


class TestDb6Random(RandomCase):

    def test_random_constraints(self) -> None:
        self.ref = oracle.connect(os.path.join(self.tmp.name, "ref.db"))
        self.addCleanup(self.ref.close)
        r = random.Random(6)
        self.same("CREATE TABLE p (id INTEGER PRIMARY KEY, u INTEGER UNIQUE, n INTEGER NOT NULL DEFAULT 1 CHECK (n < 8))")
        self.same("CREATE TABLE c (p INTEGER REFERENCES p(id) ON DELETE CASCADE, a INTEGER, b TEXT, UNIQUE (a, b))")
        self.same("CREATE TABLE d (p INTEGER REFERENCES p(id), a INTEGER)")
        self.same("CREATE INDEX ci ON c (p)")
        v = lambda high: "NULL" if r.random() < 0.1 else str(r.randint(0, high))

        #   only one broken constraint at a time has a certain message, so compare just the kind of result
        def step(sql: str) -> None:
            mine, real = self.both(sql)
            self.assertEqual("error" if isinstance(mine, str) else mine, "error" if isinstance(real, str) else real, f"{sql}: {mine} / {real}")
        for n in range(1500):
            step(r.choice([
                lambda: f"INSERT INTO p (id, u) VALUES ({v(30)}, {v(40)})", lambda: f"INSERT INTO p VALUES ({v(30)}, {v(40)}, {v(9)}), ({v(30)}, {v(40)}, 2)",
                lambda: f"INSERT INTO c VALUES ({v(30)}, {v(12)}, '{r.choice('xyz')}')", lambda: f"INSERT INTO d VALUES ({v(30)}, {v(12)})",
                lambda: f"UPDATE p SET n = {v(9)}, u = {v(40)} WHERE id = {v(30)}", lambda: f"UPDATE p SET id = {v(30)} WHERE id = {v(30)}",
                lambda: f"UPDATE c SET p = {v(30)}, a = {v(12)} WHERE p = {v(30)} AND b = '{r.choice('xyz')}' AND a = {v(12)}",
                lambda: f"DELETE FROM p WHERE id = {v(30)}", lambda: f"DELETE FROM d WHERE p = {v(30)}", lambda: f"DELETE FROM c WHERE a = {v(12)} AND b = '{r.choice('xyz')}'"
            ])())
            if n % 25 == 0:
                for table in ("p", "c", "d"):
                    self.same(f"SELECT * FROM {table}")
                self.same(f"SELECT * FROM p JOIN c ON p.id = c.p WHERE c.p = {v(30)}")


class TestDb7Random(RandomCase):

    def test_random_transactions(self) -> None:
        self.ref = oracle.connect(os.path.join(self.tmp.name, "ref.db"))
        self.addCleanup(self.ref.close)
        r = random.Random(77)
        self.same("CREATE TABLE t (a INTEGER UNIQUE, b TEXT)")
        for n in range(1500):
            a = r.randint(0, 25)
            self.same(r.choice([ f"INSERT INTO t VALUES ({a}, 'n{n}')", f"INSERT INTO t VALUES ({a}, 'n{n}')", f"UPDATE t SET b = 'u{n}' WHERE a = {a}", f"DELETE FROM t WHERE a = {a}", "BEGIN", "COMMIT", "ROLLBACK",
                "SAVEPOINT x", "SAVEPOINT y", "ROLLBACK TO x", "ROLLBACK TO y", "RELEASE x", "RELEASE y", f"CREATE TABLE t{a % 3} (z INTEGER)", f"DROP TABLE t{a % 3}", f"CREATE INDEX i{a % 3} ON t (b)", f"DROP INDEX i{a % 3}" ]))
            if n % 10 == 0:
                self.same("SELECT * FROM t")
            if n % 200 == 199:
                self.reopen()
                self.ref.close()
                self.ref = oracle.connect(os.path.join(self.tmp.name, "ref.db"))
                self.same("SELECT * FROM t")
