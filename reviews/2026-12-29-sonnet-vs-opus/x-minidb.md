# Blind review: minidb (x)

Method: both versions of each pair were read fully and run through the same scripts: about 230 hand-written
statements on expressions and names, 130 on constraints, a differential fuzzer with random schemas, indexes, DML,
joins, subqueries, and grouping (pair1: about 26,000 statements, pair2: about 46,000), and for pair1 a
transaction fuzzer against a model plus cuts, zero-fills, and bit flips at every byte of the last commit.
For pair1, the fuzzer skipped differences where one version gave `datatype mismatch`, as they treat texts as truth values
differently; so an error hidden behind such a difference would not have been found.
All own test suites pass (pair1: A 106, B 140 tests; pair2: A 114, B 117).

In the scripts below, `X` is `minidb.connect(<new file>).execute`, run with the version's folder on `sys.path`.

## pair1 (complete database)

| Aspect | Better | Reason |
|---|---|---|
| correctness | B | The fuzzers found no wrong result in either one, but A silently drops a commit of another connection, while B only names a wrong token in some syntax errors. |
| robustness | B | B refuses a write if the file was changed, caches uncorrelated subqueries, and cleans up a crashed compaction; A re-runs such a subquery per row and takes seconds for small tables. |
| structure | B | B has separate `query.py`, `transaction.py`, `constraints.py`, `index.py`; A puts name resolution, planning, joins, DML, DDL, and index choice into one `executor.py` of 742 lines. |
| readability | B | Both are commented well; A has long functions (`plan_select` about 140 lines, `infallible` about 90 lines of type and bit-length inference), B is cut smaller, apart from a dense `SelectQuery.__init__`. |
| own tests | B | Both cover kill, cut-off, and compaction; B adds a random transaction test with full state comparison, failed `fsync`, torn blocks, and a kill during compaction, split by topic instead of one file of 1,100 lines. |

Confirmed defects:

1. **A, medium** (db7 Durability: "once a commit returned, its changes survive"): with two open connections, the
   second one overwrites the file with its own state, and the returned commit of the first one is lost without an error.
   This is intended there ("the last writer wins" in `Connection.save`), but the README does not mention it.
   The plan does not define concurrent connections, so this is medium and not high.
   `a=connect(p); a.execute("CREATE TABLE t (a INTEGER)"); b=connect(p); a.execute("INSERT INTO t VALUES (1)"); b.execute("INSERT INTO t VALUES (2)")`,
   then close both, reopen, `SELECT * FROM t`.
   Expected: `(1,)` is there, or the second insert fails. Actual A: `[(2,)]`.
   B: the second insert fails with `database was changed by another connection`, final `[(1,)]`.
2. **B, low** (db1 Messages: "the first token which does not fit"): an incomplete column constraint is reported at its
   first word. `X("CREATE TABLE a (x INTEGER NOT 5)")`.
   Expected: `syntax error near "5"` (as A). Actual B: `syntax error near "NOT"`.
   In the same way, `x INTEGER PRIMARY)` gives `near "PRIMARY"` instead of `near ")"`.

Observations which are not counted (no plan point, or an open one):

- A evaluates an uncorrelated subquery once per row, and `AND` does not skip it. With 2,000 rows,
  `SELECT COUNT(*) FROM t WHERE id<500 AND id IN (SELECT id FROM t WHERE id<500)` takes 8.2 s in A and below 0.01 s in B;
  `id = (SELECT MAX(id) FROM t)` takes 1.6 to 2.5 s against below 0.01 s. With 20,000 rows, A did not finish
  the `IN` query with 3,000 values within the 60 s limit of the whole script (B: 0.03 s). This matters most in practice.
- A copies the row dictionary and the changed indexes for each statement: 3,000 single inserts in one transaction on
  20,000 rows take 0.88 s (B: 0.07 s). This is far within the limits of the plan.
- After a compaction, cutting the last byte loses only the last commit in A, but in B it can give a state which never
  existed (table `u` empty, `t` complete). The compacted file is synced before the rename and is not "written by the last
  commit", so this is not a defect, but A is more careful.
- B allows to drop the unique index on which a foreign key relies, and then duplicates in the referenced column.
  A refuses this. The plan only demands uniqueness at `CREATE TABLE`.
- A text as a truth value is false in A, and `datatype mismatch` in B. `1 % 0.0` is `NULL` in A, and a mismatch in B.
  `1e999-1e999` is `nan` in A, and `NULL` in B. `1 = NOT 1` is a syntax error in A, and 0 in B. All are open points.
- A flipped bit in the checksum of the last commit gives `file is not a database` in B at 3 positions, while A opens with
  the state before. This is no torn write.
- Both: no error at any cut or zero-filled tail of the last commit, all six failing writes leave the state as it was,
  no deviation from the transaction model in 120 random runs each.

VERDICT minidb pair1: B (clear)

## pair2 (only db6: constraints and indexes)

| Aspect | Better | Reason |
|---|---|---|
| correctness | B | No different result in about 46,000 fuzzed statements; A rebuilds all indexes for each `DELETE`, and names wrong tokens in syntax errors. |
| robustness | B | A gets unusable with many single deletes and cascades, also on each later opening; A in turn protects a unique index which a foreign key needs. |
| structure | B | B keeps the index and the decision about its use together in `index.py`; A has a good `constraints.py`, but puts 150 lines of type inference and lookup into `query.py`. B's constraint checks make its `catalog.py` larger. |
| readability | B | B's table `RULES` of result kinds is easier to follow than A's long `match` over symbol names in `result_types`; both are commented well. |
| own tests | B | B compares about 40 queries with and without indexes including their errors, and tests old files with all change kinds, deep cascades, and unchanged file bytes after a failure; A tests which conditions use an index more precisely. |

Confirmed defects:

1. **A, medium** (db6 Index Usage: `DELETE` and the constraint checks use the index "instead of reading the whole table"):
   the row is found by the index, but `Table.replace_rows` then copies the table and rebuilds every index from all rows,
   for each deleted statement and again when the file is loaded, as the log replays each delete.
   `X("CREATE TABLE t (id INTEGER PRIMARY KEY)")`, insert the ids 0 to 19999, then 500 times `DELETE FROM t WHERE id=<i>`.
   Expected: about the costs of the lookups. Actual A: 4.2 s, and 3.4 s for the next `connect`. B: 0.01 s and 0.01 s.
   With a second table of 20,000 rows, which references the first one by `ON DELETE CASCADE`, 200 deletes take 14 s and
   the next `connect` 11 s in A (B: 0.01 s and 0.07 s).
2. **A, low** (db1 Messages: "the first token which does not fit"): `X("CREATE TABLE a (x INTEGER REFERENCES b(y) ON DELETE)")`.
   Expected: `syntax error near ")"` (as B). Actual A: `syntax error near "ON"`.
   In the same way, `x INTEGER NOT 5` gives `near "NOT"` instead of `near "5"`, and `x INTEGER PRIMARY)` gives `near "PRIMARY"`.

No defect of B was confirmed.

Observations which are not counted:

- B allows to drop a unique index which a foreign key references, and its own test asserts this. Then the referenced
  column takes duplicates. A refuses with `FOREIGN KEY constraint failed`, which is the safer reading.
- For a missing referenced table, A fails with `no such table: nope` and B with `foreign key mismatch: c1`. Both fit a plan point.
- B accepts `INTEGER DEFAULT 'q'` at `CREATE TABLE` and fails at the insert, A fails at once.
- A also indexes each single column of a composite key, so `WHERE a = 1` uses a key on `(a, b)`. B needs all its columns.
- Neither one hides an error of a skipped row by an index (checked with texts, huge integers, subqueries, joins),
  and in both all six kinds of statements leave the state unchanged if the file cannot be written.

VERDICT minidb pair2: B (clear)
