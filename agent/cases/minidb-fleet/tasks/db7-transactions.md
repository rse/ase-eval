---
Type:      text/vnd.ase.task
Id:        db7-transactions
Status:    PLANNED
Kind:      CRAFTING
After:     db6-constraints
---

#   TASK: Transactions and Crash Recovery of MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Transactions**: `BEGIN [TRANSACTION]`, `COMMIT [TRANSACTION]`,
    and `ROLLBACK [TRANSACTION]`. Within a transaction, its own changes are
    visible. `ROLLBACK` undoes all of them, including created and dropped
    tables and indexes. `execute` returns 0 for all of them.

-   [ ] DOM: **Single Statements**: Without a transaction, each statement is
    one of its own, which is committed once `execute` returns.

-   [ ] DOM: **Failed Statement**: A failing statement within a transaction
    undoes only itself. The transaction stays open, with its earlier changes.

-   [ ] IFC: **Transaction Errors**: `cannot start a transaction within a
    transaction`, `cannot commit - no transaction is active`, and `cannot
    rollback - no transaction is active`.

-   [ ] IFC: **Savepoints**: `SAVEPOINT <name>`, `ROLLBACK TO [SAVEPOINT]
    <name>`, and `RELEASE [SAVEPOINT] <name>`. `ROLLBACK TO` undoes everything
    after the savepoint, which itself stays, while later ones are gone.
    `RELEASE` removes it with all later ones, and keeps the changes. The names
    are case-insensitive, and the latest one of the same name counts. An
    unknown one fails with `no such savepoint: <name>`.

-   [ ] DOM: **Savepoint Transaction**: A `SAVEPOINT` without a transaction
    starts one, and the `RELEASE` of this first savepoint commits it. `COMMIT`
    and `ROLLBACK` end all savepoints.

-   [ ] DOM: **Close**: Closing a connection (or ending the command line) with
    an open transaction rolls it back.

-   [ ] DOM: **Durability**: Once a commit returned, its changes survive a
    kill of the process at any time (`SIGKILL`). They are written with
    `os.fsync`.

-   [ ] DOM: **Atomic Commit**: A kill at any time, also in the middle of a
    commit, leaves a database which opens without any error, and contains each
    transaction either completely or not at all.

-   [ ] DOM: **Torn Write**: The same holds if the last write only reached the
    disk partly: a database file whose end was cut off at any byte written by
    the last commit opens with the state before this commit. Additional files
    next to the database file are allowed only while a connection is open or
    after a crash.

-   [ ] DOM: **Compatibility**: A database file written by the state before
    this task can still be opened.

-   [ ] IFC: **README**: The section `## Sample Session` of `README.md` is
    extended by a transaction which is rolled back, and a query showing that
    it had no effect. It always holds exactly one fenced block of the language
    `sql` with a complete script, followed by exactly one fenced block of the
    language `text` with the exact output of running this script by `python3
    -m minidb` on a new database.

##  DESIGN (HOW)

-   [ ] ARC: **Log**: A commit appends only its changes to the end of the
    database file, with a checksum per commit, instead of writing the whole
    file again. The file is compacted on closing if it is worth it, by writing
    a new file and renaming it.

-   [ ] IMP: **Undo**: A rollback undoes the recorded changes, instead of
    keeping a copy of all tables.

##  VERIFICATION (WHEN)

-   [ ] CON: **Commit Speed**: With a table of 20,000 rows, 500 single
    `INSERT` statements outside of a transaction take less than 10 seconds.

-   [ ] CON: **Rollback**: After `BEGIN`, dropping a table with an index,
    creating another one, and `ROLLBACK`, the first one is there with all its
    rows, its constraints, and its index, and the second one is not.

-   [ ] CON: **Nested**: After `SAVEPOINT a`, an insert, `SAVEPOINT b`,
    another insert, `ROLLBACK TO a`, and `COMMIT`, none of both inserts is
    there, and `RELEASE b` before the commit fails with `no such savepoint:
    b`.

-   [ ] CON: **Kill**: A process, which moves amounts between two accounts in
    transactions, is killed at 10 random times. Afterwards, the sum over both
    accounts is always the same.

-   [ ] CON: **Cut Off**: After three commits, cutting the last byte off the
    database file (as left by a killed process) opens with the state after the
    second commit.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass, except for
    an assertion which contradicts a point of this plan and is adapted to it,
    and everything the README describes still works.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
