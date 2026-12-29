# Blind review y / minidb

## pair1 (complete database after db1 to db7)

| Aspect | Better | Reason |
|---|---|---|
| Correctness | A | A has two low edge defects; B silently loses committed data with a second connection. |
| Robustness | A | B re-runs uncorrelated subqueries per row (5000-row `IN (SELECT)`: 38 s in the join script, A 0.02 s) and never cleans left-over `.tmp` files; A refuses a stale writer. |
| Structure | A | A separates query, executor, transaction and storage; B's 742-line `executor.py` mixes planning, DML, DDL and type analysis, and `connection.py` holds transactions. |
| Readability | A | A's query planning is in small classes; B's `plan_select` and `infallible` are very long functions. |
| Own tests | A | Both suites pass (A 140, B 106); of sampled mutants A's caught all 11 applied, B's missed two non-equivalent ones (negative OFFSET, damaged complete last line). |

Both passed: 40 SIGKILL rounds, truncation at every byte of the last (uncompacted) commit, differential SQL, FK, savepoint
and index-versus-no-index fuzzing (no result differences beyond the points below and open points).

### Confirmed defects

1. **B, medium** (DOM Durability): two connections on one new file; the second one's statement rewrites the file from its
   stale state and drops the first one's committed table.
   `a=connect(p); b=connect(p); a.execute('CREATE TABLE t(a INTEGER)'); a.execute('INSERT INTO t VALUES(1)');`
   `b.execute('CREATE TABLE u(a INTEGER)'); a.close(); b.close(); connect(p).execute('SELECT * FROM t')`
   Expected `[(1,)]` (or an error for `b`); actual `no such table: t`, all calls having returned successfully.
   (A: `b` fails with `database was changed by another connection`.) The plan does not describe concurrent connections.
2. **A, low** (DOM Torn Write / Atomic Commit): compaction on close writes one commit line per change, so a cut compacted
   file shows part of a transaction. Create `t`, insert 3000 rows of 40 characters, `DELETE FROM t WHERE a>5`, then
   `BEGIN; CREATE TABLE u(a INTEGER); INSERT INTO u VALUES (1); COMMIT`, close, cut the last byte, `SELECT * FROM u`.
   Expected `no such table: u`; actual `[]` (table without its row). With only one table of rows, the cut leaves it
   empty. B keeps the last commit as its own line. Only reachable by truncating after a compaction.
3. **A, low** (IFC Savepoints): `SAVEPOINT savepoint; ROLLBACK TO savepoint` (also `RELEASE savepoint`) gives
   `syntax error near end of input`; expected success, as `SAVEPOINT savepoint` is accepted (B works).

Not counted (open points): text in `AND`/`NOT` (A `datatype mismatch`, B false); `1e400-1e400` (A `NULL`, B `nan`);
B rejects `"a""b"` names; error token for `1.` and unterminated texts; A accepts a mistyped `DEFAULT` until insert;
A allows dropping a unique index that backs a foreign key; subquery speed (no plan limit).

VERDICT minidb pair1: A (clear)

## pair2 (db6 constraints and index use only)

| Aspect | Better | Reason |
|---|---|---|
| Correctness | A | No confirmed defect in A; B's delete path and replay are far from index-like (below). |
| Robustness | A | B's open time grows with deletes times rows; A stays flat. Errors and odd input behave the same otherwise. |
| Structure | = | B has a separate `constraints.py` but puts the index analysis into `query.py`; A keeps it in `index.py` but puts all constraint checks into `catalog.py`. |
| Readability | A | A's `Lookup` with its rule table is easier to follow than B's long `match` in `result_types` and apply/revert closures. |
| Own tests | A | Both pass (A 117, B 114); B misses a removed `ON`-condition safety check of the index use, A's one surviving mutant is equivalent. |

Both passed: README sample, differential FK/cascade fuzzing, index-versus-no-index fuzzing with failing expressions
(8 x 700 cases each), query fuzzing with no A/B difference.

### Confirmed defects

1. **B, medium** (IMP Index Usage; ARC Index Module "kept up to date"): every `DELETE` rebuilds all indexes of the table
   from all rows (`Table.replace_rows`), also when the log is replayed on `connect`.
   `CREATE TABLE t(id INTEGER PRIMARY KEY, a INTEGER UNIQUE, b INTEGER UNIQUE)`, 20,000 rows, 300 times
   `DELETE FROM t WHERE id=<j>`, close, `connect`. Expected: fast lookups and open; actual: 11.7 s for the deletes and
   8.3 s for `connect` (A: 0.02 s and 0.06 s). The cost of opening keeps growing with each delete.

Not counted (open points): composite index not used for a `WHERE` on only one of its columns by A (B indexes each
column); A allows dropping a unique index backing a foreign key, and recreating a referenced table without a unique
column; differing messages for an unknown referenced table.

VERDICT minidb pair2: A (clear)
