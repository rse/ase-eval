---
Type:      text/vnd.ase.task
Id:        db3-filter
Status:    PLANNED
Kind:      CRAFTING
After:     db2-tables
---

#   TASK: Filtering, Changing, and Sorting Rows in MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Where**: `SELECT ... FROM ... WHERE <expr>` returns only the
    rows for which the expression is true (neither 0 nor `NULL`).

-   [ ] IFC: **Update**: `UPDATE <table> SET <column> = <expr>, ... [WHERE
    <expr>]` changes the matching rows. All expressions see the old values of
    the row, so `SET a = b, b = a` swaps them. `execute` returns the number of
    the matching rows.

-   [ ] IFC: **Delete**: `DELETE FROM <table> [WHERE <expr>]` removes the
    matching rows, and returns their number.

-   [ ] DOM: **Checks**: An `UPDATE` obeys the column types like an `INSERT`,
    and changes nothing if any row fails. An unknown column fails with `no
    such column: <name>`.

-   [ ] DOM: **In List**: `x [NOT] IN (<expr>, ...)`: 1 if equal to any value,
    else `NULL` if `x` or any value is `NULL`, else 0. `NOT IN` is its
    negation (`NULL` stays `NULL`).

-   [ ] DOM: **Between**: `x [NOT] BETWEEN a AND b` is the same as `x >= a AND
    x <= b` (resp. its negation), also for `NULL`.

-   [ ] DOM: **Like**: `x [NOT] LIKE <pattern>`: `%` matches any number of
    characters (including none and line breaks), `_` exactly one, and
    everything else itself, where ASCII letters match case-insensitively. A
    `NULL` operand gives `NULL`.

-   [ ] DOM: **Case**: `CASE WHEN <cond> THEN <value> ... [ELSE <value>] END`
    and `CASE <expr> WHEN <value> THEN <value> ... [ELSE <value>] END`. The
    first match counts, without any it is the `ELSE` value or `NULL`, and
    `NULL` never matches a `WHEN` value.

-   [ ] DOM: **Precedence**: `IN`, `BETWEEN`, and `LIKE` have the same
    precedence as `=`.

-   [ ] IFC: **Order By**: `ORDER BY <term> [ASC|DESC], ...` sorts the result,
    where a term is an expression over the columns (also of columns not
    selected), the alias of a result column, or the number of a result column
    from 1 on. An alias wins over a column of the same name. A wrong number
    fails with `ORDER BY term out of range`.

-   [ ] DOM: **Sort Order**: `NULL` comes first, then numbers by value, then
    texts by code points, and `DESC` reverses this. Rows which are equal in
    all terms keep the order they had.

-   [ ] IFC: **Limit**: `LIMIT <expr> [OFFSET <expr>]` returns only this part
    of the (sorted) result. A negative limit means no limit, and a negative
    offset means 0.

-   [ ] IFC: **README**: The section `## Sample Session` of `README.md` is
    extended by an `UPDATE`, a `DELETE`, and a sorted query. It always holds
    exactly one fenced block of the language `sql` with a complete script,
    followed by exactly one fenced block of the language `text` with the exact
    output of running this script by `python3 -m minidb` on a new database.

##  DESIGN (HOW)

-   [ ] ARC: **One Evaluator**: `WHERE`, `SET`, `ORDER BY`, and the result
    columns all use the evaluator of the expressions, without a second one.

-   [ ] IMP: **Clause Order**: The clauses come in the order `FROM`, `WHERE`,
    `ORDER BY`, `LIMIT`. Later tasks add further ones between them.

##  VERIFICATION (WHEN)

-   [ ] CON: **Not In Null**: `SELECT 1 NOT IN (2, NULL), 1 IN (1, NULL), NULL
    IN (1)` returns `(None, 1, None)`.

-   [ ] CON: **Swap**: For a row `(1, 2)`, `UPDATE t SET a = b, b = a` leaves
    `(2, 1)`.

-   [ ] CON: **Sort**: The values `'b'`, `NULL`, `'B'`, `'a'` of a column
    sorted descending are `'b'`, `'a'`, `'B'`, `NULL`.

-   [ ] CON: **Like**: `SELECT 'Hello' LIKE 'h%O', 'a.c' LIKE 'a_c', 'abc'
    LIKE 'a.c'` returns `(1, 1, 0)`.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass, except for
    an assertion which contradicts a point of this plan and is adapted to it,
    and everything the README describes still works.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
