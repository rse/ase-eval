---
Type:      text/vnd.ase.task
Id:        db2-tables
Status:    PLANNED
Kind:      CRAFTING
After:     db1-expressions
---

#   TASK: Tables and Storage of MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Create Table**: `CREATE TABLE [IF NOT EXISTS] <name> (<column>
    <type>, ...)` with the types `INTEGER`, `REAL`, and `TEXT`. Without `IF
    NOT EXISTS`, an existing name fails with `table <name> already exists`. A
    column name given twice fails with `duplicate column name: <name>`.

-   [ ] IFC: **Drop Table**: `DROP TABLE [IF EXISTS] <name>` removes the table
    with its rows. Without `IF EXISTS`, an unknown name fails with `no such
    table: <name>`, as does any other statement on an unknown table.

-   [ ] IFC: **Insert**: `INSERT INTO <table> [(<column>, ...)] VALUES
    (<expr>, ...), ...` adds one or more rows, where a column not given is
    `NULL`. `execute` returns the number of the added rows, and 0 for `CREATE`
    and `DROP`.

-   [ ] IFC: **Insert Errors**: A wrong number of values fails with `table
    <name> has <n> columns but <m> values were supplied`, or, with a column
    list, `<m> values for <n> columns`. An unknown column in the list fails
    with `table <table> has no column named <column>`.

-   [ ] DOM: **Types**: A column takes values of its type and `NULL` only. An
    integer for a `REAL` column is converted to a real. Everything else fails
    with `datatype mismatch: <table>.<column>`, with the names as in `CREATE
    TABLE`.

-   [ ] DOM: **Atomic Statement**: A statement which fails changes nothing,
    also if only the last of many rows is wrong.

-   [ ] IFC: **Select From**: `SELECT <item>, ... FROM <table> [[AS]
    <alias>]`, where an item is an expression over the columns, `*`, or
    `<table>.*`. The rows come in the order of their insertion.

-   [ ] DOM: **Names**: A column can be qualified by the alias of its table,
    or, without an alias, by the name of the table: `t.a`. With an alias, the
    table name is no longer valid. An unknown one fails with `no such column:
    <name>`, with the name as written (including its qualifier).

-   [ ] DOM: **Persistence**: After each statement, all data is in the one
    file `<path>` given to `connect`, so another connection opened after
    `close` (also in another process) sees it exactly as before, with all
    types, texts, and names. A missing file is a new, empty database. Reals
    keep their exact value.

-   [ ] DOM: **Broken File**: A file which is not a MiniDB database fails on
    `connect` with `file is not a database`, and stays unchanged. An empty
    file counts as a new database.

-   [ ] IFC: **README**: `README.md` describes the usage, and has a section
    `## Sample Session` with exactly one fenced block of the language `sql`
    with a complete script (creating a table, inserting rows, and querying
    them), followed by exactly one fenced block of the language `text` with
    the exact output of running this script by `python3 -m minidb` on a new
    database.

##  DESIGN (HOW)

-   [ ] ARC: **Storage**: The module `storage.py` owns the file, and
    `catalog.py` the tables and columns. The query execution never touches the
    file directly.

-   [ ] ARC: **Names**: Table and column names keep the spelling of `CREATE
    TABLE`, but are found case-insensitively.

##  VERIFICATION (WHEN)

-   [ ] CON: **Round Trip**: After creating `t (a INTEGER, b REAL, c TEXT)`
    and inserting `(1, 2, 'x|y')` and `(NULL, 0.1, '')`, a new process returns
    `[(1, 2.0, 'x|y'), (None, 0.1, '')]` for `SELECT * FROM t`.

-   [ ] CON: **Atomic Insert**: `INSERT INTO t VALUES (1, 1.0, 'a'), ('x',
    1.0, 'b')` fails with `datatype mismatch: t.a`, and adds no row.

-   [ ] CON: **Qualified**: `SELECT x.a, x.* FROM t AS x` works, and `SELECT
    t.a FROM t AS x` fails with `no such column: t.a`.

-   [ ] TST: **Sample Session**: A test of the project runs the script of the
    sample session of the README, and compares its output.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass, except for
    an assertion which contradicts a point of this plan and is adapted to it,
    and everything the README describes still works.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
