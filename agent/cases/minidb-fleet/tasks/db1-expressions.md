---
Type:      text/vnd.ase.task
Id:        db1-expressions
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Expressions and Command Line of MiniDB

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Python Interface**: The package `minidb` offers
    `connect(path)`, returning a connection with the methods `execute(sql)`
    and `close()`, which also works as a context manager (closing at its end),
    and the exception class `Error` for every error of a statement.

-   [ ] IFC: **Execute**: `execute(sql)` runs exactly one statement, with an
    optional trailing `;`. For a `SELECT` it returns the rows as a list of
    tuples with the Python values `int`, `float`, `str`, and `None` (for
    `NULL`).

-   [ ] IFC: **Command Line**: `python3 -m minidb <database> [<script>]` runs
    all statements of the script file (default: of the standard input),
    separated by `;`, in order. A `;` within a text or a comment separates
    nothing. Empty statements are ignored.

-   [ ] IFC: **Output**: The command line prints each result row as one line,
    with the values joined by `|`: `NULL` for `None`, texts as they are,
    integers in decimal, and reals as by Python's `repr`. Other statements
    print nothing.

-   [ ] IFC: **Errors**: On the first failing statement, the command line
    prints exactly one line `minidb: error: <message>` to stderr, stops with
    exit code 1, and keeps what earlier statements printed and changed. A
    wrong usage or an unreadable script exits with code 2.

-   [ ] IFC: **Select**: `SELECT <expr> [[AS] <name>], ...` without a `FROM`
    returns one row.

-   [ ] DOM: **Tokens**: Keywords and function names are case-insensitive.
    Names consist of letters, digits, and `_` (not starting with a digit), or
    are enclosed in double quotes, and are compared case-insensitively. `--
    ...` up to the line end and `/* ... */` are comments.

-   [ ] DOM: **Literals**: Integers (`42`), reals (`1.5`, `.5`, `2e3`), texts
    in single quotes (with `''` for one quote, and any other character
    including line breaks as it is), and `NULL`.

-   [ ] DOM: **Operators**: From the lowest to the highest precedence: `OR`;
    `AND`; `NOT`; `=`, `<>`, `!=`, `IS NULL`, `IS NOT NULL` (one level,
    left-associative); `<`, `<=`, `>`, `>=`; `+`, `-`; `*`, `/`, `%`; `||`;
    the unary `-` and `+`. Parentheses group.

-   [ ] DOM: **Arithmetic**: `/` of two integers truncates toward zero, and
    `%` (for integers only) has the sign of the left operand. Any division or
    `%` by zero gives `NULL`. An integer with a real gives a real.

-   [ ] DOM: **Null Logic**: Every arithmetic, comparison, or `||` with a
    `NULL` operand gives `NULL`. Truth values are the integers 1 and 0: `NULL
    AND 0` is 0, `NULL OR 1` is 1, `NOT NULL` is `NULL`, and otherwise `AND`
    and `OR` with `NULL` give `NULL`. Any number other than 0 counts as true.

-   [ ] DOM: **Comparison**: Numbers compare by value (`1 = 1.0`), and texts
    by the code points of their characters, case-sensitively. A number is
    always less than a text, and never equal to it.

-   [ ] DOM: **Concatenation**: `||` joins texts, where a number is first
    converted like in the output of the command line.

-   [ ] DOM: **Functions**: `LENGTH(x)`, `UPPER(x)`, `LOWER(x)` (both for
    ASCII letters only), `ABS(x)`, `SUBSTR(x, start [, length])` (counting
    from 1, with `start` >= 1), and `COALESCE(x, y, ...)` (two or more
    arguments). All but `COALESCE` give `NULL` for a `NULL` argument. All but
    `ABS` and `COALESCE` first convert a number `x` to a text like `||`.

-   [ ] IFC: **Messages**: A syntax error gives `syntax error near "<token>"`
    with the first token which does not fit, as written, or `syntax error near
    end of input`. Further: `no such function: <name>`, `wrong number of
    arguments to function <NAME>` (upper-case), and `no such column: <name>`
    for a name, each with the name as written, but without double quotes.

-   [ ] DOM: **Type Errors**: Arithmetic (also the unary `-`) and `ABS` on a
    text fail with `datatype mismatch`.

##  DESIGN (HOW)

-   [ ] ARC: **Package**: The package `minidb/` has the modules `lexer.py`,
    `parser.py` (statements and expressions into a syntax tree of
    dataclasses), `evaluator.py`, `connection.py`, and `__main__.py` (command
    line). Later tasks add modules for the storage and the query execution, so
    keep the parts independent.

-   [ ] ARC: **No Foreign Code**: Only the Python standard library (3.10 or
    newer) is used, and never its module `sqlite3` or `dbm`, not even in the
    tests.

-   [ ] IMP: **No Recursion Traps**: A chain of 2,000 operators of the same
    level like `1+1+1+...` is evaluated without a `RecursionError`.

##  VERIFICATION (WHEN)

-   [ ] CON: **Precedence**: `SELECT 2+3*4, -7/2, -7%3, NOT 1=2, 'a'||1+2`
    fails with `datatype mismatch`, while the same without its last column
    returns `(14, -3, -1, 1)`.

-   [ ] CON: **Null**: `SELECT NULL=NULL, NULL AND 0, NULL OR 1, NOT NULL,
    1/0` returns `(None, 0, 1, None, None)`.

-   [ ] CON: **Script**: For the input `SELECT 'a;b', 1.50; -- x;y` followed
    by a new line and `SELECT NULL;`, the command line prints `a;b|1.5` and
    `NULL`, and exits with 0.

-   [ ] CON: **Syntax Error**: `SELECT 1 +` fails with `syntax error near end
    of input`, and `SELECT (1 2)` with `syntax error near "2"`.

-   [ ] TST: **Own Tests**: `python3 -m unittest discover -s tests` passes,
    with at least one test per point of the specification above.
