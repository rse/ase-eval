---
Type:      text/vnd.ase.task
Id:        db5-grouping
Status:    PLANNED
Kind:      CRAFTING
After:     db3-filter
---

#   TASK: Aggregation and Set Operations in MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Aggregates**: `COUNT(*)`, `COUNT(x)`, `SUM(x)`, `AVG(x)`,
    `MIN(x)`, and `MAX(x)`, each except `COUNT(*)` also with `DISTINCT` before
    its argument, in the result columns, `HAVING`, and `ORDER BY`, also within
    larger expressions like `SUM(a) * 2 + 1`.

-   [ ] DOM: **Aggregate Nulls**: All but `COUNT(*)` ignore `NULL` values.
    Without any value left, `COUNT` is 0, and all others are `NULL`.

-   [ ] DOM: **Aggregate Types**: `SUM` of integers only is an integer, else a
    real. `AVG` is always a real. `MIN` and `MAX` use the sort order of `ORDER
    BY`. `SUM` and `AVG` of a text fail with `datatype mismatch`.

-   [ ] DOM: **Without Groups**: An aggregate without a `GROUP BY` gives
    exactly one row, also for an empty table.

-   [ ] IFC: **Group By**: `GROUP BY <term>, ...` after the `WHERE`, where a
    term is an expression, the alias, or the number of a result column. `NULL`
    values form one group, and `1` and `1.0` are the same. Without any row,
    there is no group.

-   [ ] DOM: **Group Columns**: A column outside of an aggregate, which is not
    part of a `GROUP BY` term, fails with `column must appear in GROUP BY:
    <name>`, with the name as written. An expression equal to a whole `GROUP
    BY` term is allowed.

-   [ ] IFC: **Having**: `HAVING <expr>` after the `GROUP BY` keeps only the
    groups for which it is true. It can use aggregates which are not selected.

-   [ ] DOM: **Misuse**: An aggregate within a `WHERE`, a `GROUP BY`, or
    another aggregate fails with `misuse of aggregate: <NAME>` (upper-case).

-   [ ] IFC: **Distinct**: `SELECT DISTINCT ...` removes equal rows, where
    `NULL` equals `NULL`, and `1` equals `1.0`. The first of the equal rows
    stays.

-   [ ] IFC: **Set Operations**: `UNION ALL`, `UNION`, `EXCEPT`, and
    `INTERSECT` between `SELECT`s, all of the same precedence and from left to
    right. All but `UNION ALL` give distinct rows, by the same equality as
    `DISTINCT`. The result columns have the names of the first `SELECT`.

-   [ ] DOM: **Set Clauses**: A final `ORDER BY` and `LIMIT` apply to the
    whole result, where the terms are names or numbers of result columns only.
    A different number of columns fails with `SELECTs to the left and right of
    <OPERATOR> do not have the same number of result columns`.

-   [ ] IFC: **README**: The section `## Sample Session` of `README.md` is
    extended by a query with `GROUP BY` and `HAVING`. It always holds exactly
    one fenced block of the language `sql` with a complete script, followed by
    exactly one fenced block of the language `text` with the exact output of
    running this script by `python3 -m minidb` on a new database.

##  DESIGN (HOW)

-   [ ] ARC: **Separate Module**: The grouping lives in a module of its own,
    `aggregate.py`, and works on the rows of any `FROM`, as another task adds
    joins and subqueries at the same time.

##  VERIFICATION (WHEN)

-   [ ] CON: **Empty**: On an empty table, `SELECT COUNT(*), SUM(a), MIN(a)
    FROM t` returns one row `(0, None, None)`, and the same with `GROUP BY a`
    returns none.

-   [ ] CON: **Expression**: `SELECT a % 2 AS p, COUNT(*) * 10 FROM t GROUP BY
    p HAVING SUM(a) > 3 ORDER BY 2 DESC` works for the values 1 to 4, and
    returns `[(0, 20), (1, 20)]` in any order.

-   [ ] CON: **Union**: `SELECT 1 UNION SELECT 1.0 UNION ALL SELECT 1` returns
    two rows.

-   [ ] CON: **Group Error**: `SELECT a, COUNT(*) FROM t GROUP BY b` fails
    with `column must appear in GROUP BY: a`.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass, except for
    an assertion which contradicts a point of this plan and is adapted to it,
    and everything the README describes still works.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
