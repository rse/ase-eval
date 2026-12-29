# Blind review: z/minidb (two pairs, each a complete database after db1 to db7)

How it was tested: all code read; own tests of all four run (all pass: 102, 143, 103, 140 tests in 2 to 5 s);
about 330 hand-written statements; 11 seeds of random queries (about 28,000 statements) and 2 seeds of random
constraint/transaction scripts (about 70,000 statements), compared over all four versions; cut-off of the file at
every byte of 6 commits; 25 SIGKILLs per version; two open connections; failing `fsync`; damaged files; timings.
The cut-off and kill tests found no fault in any version. With the random queries, the only differences came
from `ORDER BY 1.5` (an open point). With the random constraint scripts, only the choice between two
applicable error messages differed (also open).

Reproduction scripts below use `c = minidb.connect(path)` and `c.execute(...)`.

Timings (seconds; "full" = the statement reads the whole table although the key is given):

| Statement | p1 A | p1 B | p2 A | p2 B |
|---|---|---|---|---|
| 20,000 single `DELETE ... WHERE id = n` on 20,000 rows | 2.3 | 0.5 | stopped at 50 s after 6,149 | 0.5 |
| `ROLLBACK` of 2,000 (p2 A: 1,128) single deletes | 1.4 | 0.00 | 11.4 | 0.00 |
| `x IN (SELECT x FROM b)`, 3,000 x 3,000 rows | 4.1 | 0.00 | 3.3 | 0.00 |
| `x > (SELECT AVG(x) FROM b)`, 3,000 x 3,000 rows | 3.2 | 0.00 | 2.2 | 0.00 |
| correlated `EXISTS`, 3,000 x 1,000 rows, no index | 1.4 | 0.00 | 1.1 | 1.2 |
| 1,000 x `id = n AND s LIKE 'te%' AND v+1 > 0` | 0.2 | 0.06 | > 12 (full) | 0.05 |
| 1,000 x `id = n AND SUBSTR(s,1,1) = 't'` | 0.2 | > 12 (full) | > 12 (full) | > 12 (full) |
| 1,000 x `id = (SELECT n)` | 0.2 | 0.04 | 11.3 (full) | 6.7 (full) |
| one `DELETE` by key on 200,000 rows | 0.0016 | 0.00002 | 0.17 | 0.00003 |
| close and reopen, about 18,000 rows and a log | 0.02 | 0.03 | 0.03 | 0.02 |

All versions are far below the limits which the plans state (lookups, inserts, commits, joins).

## pair1

| Aspect | Better | Reason |
|---|---|---|
| correctness | = | A lets an index hide an error and repeats constant subqueries per row; B has several small deviations of the grammar and names. |
| robustness | A | A reloads the file when another connection has committed, where B overwrites that commit; B is better with deep nesting and damaged compacted files. |
| structure | B | B separates query, executor, catalog, and storage; A has DDL, DML, scopes, joins, and set operations in one `executor.py` of 589 lines. |
| readability | B | B has typed nodes, docstrings with the reason, and short methods; A is compact, but `prepare` is one function of about 130 lines. |
| own tests | B | B has 143 tests in 9 files, also for failed saves and compaction; A has 102 good ones in one file, and does test the conflict of two connections. |

Confirmed defects:

- **A, medium** (db4 Scalar and In Subquery, speed): a subquery without outer columns is run again for each row, and
  `IN` compares value by value. `SELECT x FROM a WHERE x IN (SELECT x FROM b)` with 3,000 rows each.
  Expected: about linear, as in B (under 0.01 s). Actual: 4.1 s, growing with the product of the rows.
- **A, medium** (db2 Broken File): a compacted file is a single commit line, so any damage in it looks like a torn first
  commit. Insert 20,000 rows, run 5 updates of all rows, close, flip one bit in the middle, connect.
  Expected: `file is not a database` (as B). Actual: opens as an empty database (`no such table: t`).
- **A, low** (db6 Same Results): an index changes the outcome. `t` has only `(1,'x')`:
  `SELECT * FROM t WHERE a = 5 AND s + 1 = 2` fails with `datatype mismatch`; after `CREATE INDEX i ON t (a)` it
  returns `[]`. The same holds for `DELETE`. Expected: the same in both cases (as B).
- **A, low** (robustness of db1 Operators): `"SELECT " + "("*91 + "1" + ")"*91` fails with
  `expression too deeply nested`; the largest depth that worked was 86 (B: 491). The same for 100 nested subqueries (60 work).
- **B, medium** (db7 Durability): connections a and b are open, `a: INSERT ... (1)`, then `b: INSERT ... (2)`, reopen.
  Expected: both rows (as A) or an error. Actual: `[(2,)]`, the committed row of a is lost without a message.
  The README names this limit, and a test of B asserts it.
- **B, low** (db5 Having, Without Groups): `SELECT COUNT(*) FROM t HAVING COUNT(*) > 10`. Expected: `[]` (as A).
  Actual: `syntax error near "HAVING"`. Arguable, as the plan puts `HAVING` "after the `GROUP BY`".
- **B, low** (db4 Self Join): `SELECT * FROM a, a`. Expected: `ambiguous column name: ...`, as columns of both are used
  (as A). Actual: returns all combinations. (`SELECT a.* FROM a, a` does fail.)
- **B, low** (db1 Tokens): `CREATE TABLE s ("straße" INTEGER, strasse INTEGER)`. Expected: 0 (as A). Actual:
  `duplicate column name: strasse`, as names are compared by `casefold`, which is more than ignoring the case.
- **B, low** (db6 Index Usage): `WHERE id = n AND SUBSTR(s,1,1) = 't'` reads the whole table (over 12 ms instead of
  0.2 ms on 18,500 rows). It is the price for never hiding an error, but `SUBSTR(s,1,1)` cannot fail here.

Not counted (open points): B accepts `1.` and `-NOT 1`; texts of errors which the plan does not give.

Summary: both are good. B is faster on subqueries, better cut, and better tested; A is the only one of the four which
handles two connections fully. With one connection at a time, which is what the plan describes, B is preferable.

VERDICT minidb pair1: B (slight)

## pair2

| Aspect | Better | Reason |
|---|---|---|
| correctness | B | B only has small deviations; A is inconsistent for texts as conditions and slow in single deletes and subqueries. |
| robustness | B | B refuses to write over the commit of another connection and detects a damaged compacted file; A does neither. |
| structure | B | B has own modules for transactions, constraints, and execution, and one path for applying and replaying changes; A runs the statements in `connection.py`. |
| readability | B | Both are well commented; B is shorter per function, while `Query.__init__` of A has about 120 lines. |
| own tests | B | B has 140 tests in 8 files, including random transactions, checksum, failed commit, and compaction; A has 103 in one file. |

Confirmed defects:

- **A, medium** (db6 Index Module, "kept up to date"; db7 Undo): each `DELETE` copies all rows and builds all indexes
  anew. Table of 20,000 rows, `DELETE FROM t WHERE id = n` for n = 0, 1, ...
  Expected: a cost independent of the table size (B: 20,000 in 0.5 s). Actual: 6,149 in 50 s, and 0.17 s for each one
  with 200,000 rows. The `ROLLBACK` of 1,128 deletes takes 11.4 s.
- **A, medium** (db4 Scalar and In Subquery, speed): a subquery without outer columns is run again for each row:
  `x IN (SELECT x FROM b)` with 3,000 rows each takes 3.3 s (B: under 0.01 s).
- **A, medium** (db7 Durability): two open connections, both insert one row, reopen. Expected: both rows or an error
  (B: `database was changed by another connection`). Actual: `[(2,)]`, the first commit is lost without a message.
  A test asserts this, but the README does not mention it.
- **A, medium** (db2 Broken File): one flipped bit in a compacted file. Expected: `file is not a database` (as B).
  Actual: opens as an empty database (`no such table: t`).
- **A, low** (db1 Null Logic, db3 Where): a text as a condition is treated in two ways. For `t` with `(1,'x')`,
  `SELECT * FROM t WHERE s` returns the row, but `... WHERE s AND 1` returns none, and `SELECT NOT 'a'` is 1.
  Expected: one consistent rule (B: `datatype mismatch` for all).
- **A, low** (db1 Tokens): after `CREATE TABLE "Ä" (a INTEGER)`, `SELECT * FROM "ä"`. Expected: `[]` (as B).
  Actual: `no such table: ä`, as only ASCII letters are folded, although names can have other letters.
- **A, low** (db6 Index Usage): the primary key is not used once another condition has any arithmetic, `SUBSTR`, or
  subquery: `id = n AND s LIKE 'te%' AND v + 1 > 0` takes about 24 ms instead of 0.05 ms (B), and also
  `id = (SELECT n)` reads the whole table.
- **B, low** (db4 Self Join): two different tables with the same alias: `SELECT t.n FROM a t, b t`, where only `a` has
  `n`. Expected: `ambiguous column name: t.n` (as A). Actual: returns the values of `a.n`.
- **B, low** (db7 Savepoints): `SAVEPOINT savepoint` works, but `ROLLBACK TO savepoint` and `RELEASE savepoint` fail
  with `syntax error near end of input`. Expected: 0 (as A).
- **B, low** (db6 Index Usage): `id = n AND SUBSTR(s,1,1) = 't'` (over 16 ms) and `id = (SELECT n)` (6.7 ms) read the
  whole table.

Not counted (open points): both accept a `DEFAULT` of the wrong type in `CREATE TABLE`, and fail only on `INSERT`.

Summary: both give the same results in the random tests, but B scales in all tried statements which change rows, does
not lose commits, and has the better cut and tests.

VERDICT minidb pair2: B (clear)
