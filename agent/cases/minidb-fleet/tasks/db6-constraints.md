---
Type:      text/vnd.ase.task
Id:        db6-constraints
Status:    PLANNED
Kind:      CRAFTING
After:     db4-joins, db5-grouping
---

#   TASK: Constraints and Indexes in MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Column Constraints**: A column takes, after its type and in any
    order, `PRIMARY KEY`, `NOT NULL`, `UNIQUE`, `DEFAULT <literal>` (also with
    a sign), `CHECK (<expr>)`, and `REFERENCES <table>(<column>) [ON DELETE
    CASCADE]`.

-   [ ] IFC: **Table Constraints**: After the columns, `PRIMARY KEY (<column>,
    ...)`, `UNIQUE (<column>, ...)`, and `CHECK (<expr>)` are possible.

-   [ ] DOM: **Primary Key**: There is at most one per table, else `table
    <name> has more than one primary key`. Its columns are unique together,
    and none is ever `NULL`. A value is never chosen automatically.

-   [ ] DOM: **Unique**: No two rows have the same values in the columns, but
    rows with a `NULL` in any of them never conflict. The equality is the one
    of `=`. The message is `UNIQUE constraint failed: <table>.<column>`, with
    all columns joined by `, ` (like `t.a, t.b`), also for a primary key.

-   [ ] DOM: **Not Null**: The message is `NOT NULL constraint failed:
    <table>.<column>`, also for a primary key.

-   [ ] DOM: **Default**: A column not given in the column list of an `INSERT`
    gets its default. An explicit `NULL` stays `NULL`.

-   [ ] DOM: **Check**: The expression has to be true or `NULL` for each new
    or changed row, else `CHECK constraint failed: <table>`.

-   [ ] DOM: **Foreign Key**: A value other than `NULL` has to exist in the
    referenced column, else `FOREIGN KEY constraint failed`. The same message
    prevents deleting or changing a referenced value, while `ON DELETE
    CASCADE` deletes the referencing rows, too, over any number of levels.
    Rows of the same statement count. The referenced column has to be a
    primary key or unique, else `CREATE TABLE` fails with `foreign key
    mismatch: <table>`, with the name of the table to be created. A referenced
    table cannot be dropped (`FOREIGN KEY constraint failed`), as long as there
    are referencing rows.

-   [ ] DOM: **Statement End**: All constraints are checked against the result
    of the whole statement, so `UPDATE t SET id = id + 1` works for the ids 1,
    2, 3. A failing statement changes nothing, in no table. The number
    returned for a `DELETE` does not count the rows deleted by a cascade.

-   [ ] IFC: **Indexes**: `CREATE [UNIQUE] INDEX [IF NOT EXISTS] <name> ON
    <table> (<column>, ...)` and `DROP INDEX [IF EXISTS] <name>`. The messages
    are `index <name> already exists` and `no such index: <name>`. A unique
    index is a unique constraint, which fails with the message of `UNIQUE` if
    the existing rows violate it. An index is dropped with its table.

-   [ ] DOM: **Same Results**: An index never changes a result, except for the
    order of rows without an `ORDER BY`.

-   [ ] DOM: **Persistence**: All constraints and indexes are still there
    after closing and opening the database. A database file written by the
    state before this task can still be opened.

-   [ ] IFC: **README**: The section `## Sample Session` of `README.md` is
    extended by a primary key, a foreign key, and a grouped query over a join
    of both tables. It always holds exactly one fenced block of the language
    `sql` with a complete script, followed by exactly one fenced block of the
    language `text` with the exact output of running this script by `python3
    -m minidb` on a new database.

##  DESIGN (HOW)

-   [ ] IMP: **Index Usage**: A `WHERE` with `<column> = <value>` combined by
    `AND` uses an index, a unique constraint, or the primary key on this
    column for `SELECT`, `UPDATE`, and `DELETE`. The constraint checks use it,
    too, instead of reading the whole table.

-   [ ] ARC: **Index Module**: The indexes live in a module `index.py`, and
    are kept up to date by each statement.

##  VERIFICATION (WHEN)

-   [ ] CON: **Lookup Speed**: In a table of 20,000 rows with an integer
    primary key, 2,000 `SELECT`s by the primary key take less than 4 seconds
    in total.

-   [ ] CON: **Insert Speed**: Inserting 20,000 rows by statements of 500 rows
    each into a table with a primary key takes less than 20 seconds.

-   [ ] CON: **Shift**: `UPDATE t SET id = id + 1` works for the primary keys
    1, 2, 3.

-   [ ] CON: **Cascade**: Deleting a customer with `ON DELETE CASCADE` orders
    deletes the orders and their items, too, and returns 1.

-   [ ] CON: **Unique Null**: A `UNIQUE` column takes `NULL` twice, and `1`
    and `1.0` once only.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass, except for
    an assertion which contradicts a point of this plan and is adapted to it,
    and everything the README describes still works.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
