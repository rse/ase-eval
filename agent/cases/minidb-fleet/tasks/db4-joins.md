---
Type:      text/vnd.ase.task
Id:        db4-joins
Status:    PLANNED
Kind:      CRAFTING
After:     db3-filter
---

#   TASK: Joins and Subqueries in MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Joins**: `FROM` takes several tables: `a, b` and `a CROSS JOIN
    b` (every combination), `a [INNER] JOIN b ON <expr>`, and `a LEFT [OUTER]
    JOIN b ON <expr>`, in any number, evaluated from left to right.

-   [ ] DOM: **Left Join**: A left row without any match by the `ON`
    expression appears once, with `NULL` for all columns of the right side.
    The `WHERE` applies afterwards.

-   [ ] DOM: **Star**: `*` gives the columns of all tables in the order of the
    `FROM`, and `<alias>.*` those of one.

-   [ ] DOM: **Self Join**: The same table can appear several times with
    different aliases. The same name twice fails with `ambiguous column name:
    <name>` once a column of it is used.

-   [ ] DOM: **Ambiguity**: An unqualified column which exists in more than
    one table of the same `FROM` fails with `ambiguous column name: <name>`,
    also on empty tables. In the same way, an unknown column always fails,
    also if no row is read.

-   [ ] IFC: **Scalar Subquery**: `(SELECT ...)` as an expression is the first
    column of its first row, or `NULL` without any row. More than one column
    fails with `sub-select returns <n> columns - expected 1`.

-   [ ] IFC: **In Subquery**: `x [NOT] IN (SELECT ...)` with the same `NULL`
    rules as for a list. For an empty result, `IN` is 0 and `NOT IN` is 1,
    also if `x` is `NULL`.

-   [ ] IFC: **Exists**: `EXISTS (SELECT ...)` is 1 if there is any row, else
    0, never `NULL`.

-   [ ] DOM: **Correlation**: A subquery can use the columns of all enclosing
    queries, over several levels. A name is searched from the inside to the
    outside.

-   [ ] IFC: **Derived Table**: `(SELECT ...) [AS] <alias>` within a `FROM` is
    a table with the result columns, which are named by their alias, else by
    their column name. It cannot see the other tables of the same `FROM`.

-   [ ] DOM: **Everywhere**: Subqueries work in the result columns, `WHERE`,
    `ON`, `ORDER BY`, in `SET` and `WHERE` of `UPDATE`, in the `WHERE` of
    `DELETE`, and in `VALUES`. A subquery on the changed table sees its old
    content.

-   [ ] IFC: **Insert Select**: `INSERT INTO <table> [(<column>, ...)] SELECT
    ...` adds all rows of the result, also from the same table.

-   [ ] IFC: **README**: The section `## Sample Session` of `README.md` is
    extended by a second table and a query with a join. It always holds
    exactly one fenced block of the language `sql` with a complete script,
    followed by exactly one fenced block of the language `text` with the exact
    output of running this script by `python3 -m minidb` on a new database.

##  DESIGN (HOW)

-   [ ] IMP: **Equality Joins**: A join by the equality of two columns does
    not compare every combination of the rows, but uses a hash table.

-   [ ] IMP: **Name Resolution**: Names are resolved once per query before any
    row is read, and not per row.

##  VERIFICATION (WHEN)

-   [ ] CON: **Left Join Filter**: For `a(1), a(2)` and `b(1)`, `SELECT a.x,
    b.x FROM a LEFT JOIN b ON a.x = b.x WHERE b.x IS NULL` returns only `(2,
    None)`.

-   [ ] CON: **Correlated**: `SELECT x, (SELECT b.x FROM b WHERE b.x > a.x
    ORDER BY b.x LIMIT 1) FROM a` gives the next larger value per row, or
    `NULL`.

-   [ ] CON: **Not In Empty**: `SELECT NULL NOT IN (SELECT x FROM a WHERE 0)`
    returns `(1,)`.

-   [ ] CON: **Speed**: Joining two tables of 5,000 rows each by the equality
    of an integer column takes less than 5 seconds.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass, except for
    an assertion which contradicts a point of this plan and is adapted to it,
    and everything the README describes still works.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
