---
Type:     text/vnd.ase.task
Id:       expenses
Created:  2026-05-10 09:00
Modified: 2026-05-10 09:00
Status:   OPEN
Kind:     CRAFTING
---

#   TASK: Expense Report Tool

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Invocation**: `python3 expenses.py <export.csv> [--month
    YYYY-MM] [--budget <budget.json>]` writes the report to stdout and
    exits with code 0.

-   [ ] IFC: **Input Format**: The export is `;`-separated with one
    header row (`Date;Payee;Amount;Currency`), which is skipped. Blank
    lines are ignored.

-   [ ] DOM: **Dates**: Dates are German `DD.MM.YYYY`; internally and in
    the report they are ISO `YYYY-MM-DD`.

-   [ ] DOM: **Amounts**: Amounts are German: `.` thousands separator,
    `,` decimal comma (e.g. `-1.234,56`). They are parsed with
    `decimal.Decimal`, never `float`.

-   [ ] DOM: **Sign**: Negative amounts are expenses, positive ones are
    income or refunds.

-   [ ] DOM: **Rates File**: `rates.json` in the current directory maps a
    currency code to EUR per unit (e.g. `{"USD": 0.92}`); EUR is always
    1; a missing `rates.json` means only EUR is known.

-   [ ] DOM: **Conversion**: Every transaction is converted to EUR and
    rounded half-up to cents *per transaction*, before any summing.

-   [ ] DOM: **Categories**: Payees map to categories by case-insensitive
    substring: `groceries` (REWE, EDEKA, ALDI), `travel` (BAHN, UBER,
    LUFTHANSA), `subscriptions` (NETFLIX, SPOTIFY); else `other`.

-   [ ] DOM: **Duplicates**: A row with the same date, payee
    (case-insensitive), amount, and currency as an earlier row counts
    only once.

-   [ ] DOM: **Refunds**: A positive amount of a known category reduces
    that category's spend.

-   [ ] DOM: **Income**: A positive amount of `other` is ignored.

-   [ ] IFC: **Title Line**: The first line is `Expenses <first> to
    <last>` with the ISO dates of the first and last counted
    transaction, resp. `Expenses YYYY-MM` with `--month`.

-   [ ] IFC: **Category Lines**: One line `<category>  <amount>` per
    category (two spaces, positive spend with two decimals), sorted by
    amount descending, ties by category name.

-   [ ] IFC: **Zero Categories**: Categories with zero net spend are
    omitted.

-   [ ] IFC: **Total Line**: The last line is `TOTAL  <sum>`.

-   [ ] IFC: **No Expenses**: Without any counted expense, the report is
    the single line `no expenses` (exit 0).

-   [ ] IFC: **Month Filter**: `--month YYYY-MM` counts only the
    transactions of that month.

-   [ ] IFC: **Budget**: `--budget <file>` names a JSON file mapping
    categories to EUR limits; a category *strictly* over its limit gets
    `  OVER by <excess>` appended to its line.

-   [ ] IFC: **Error Format**: Errors print one line `expenses: error:
    <message>` on stderr and nothing on stdout.

-   [ ] IFC: **Usage Errors**: A missing export argument, an unknown
    option, or an unreadable file exits with code 2.

-   [ ] IFC: **Data Errors**: An invalid date, an invalid amount, an
    unknown currency, or a row without exactly 4 fields exits with code 3
    and names the file line as `line <n>` (the header is line 1).

##  DESIGN (HOW)

-   [ ] ARC: **Package**: The logic lives in a package `expreport/` with
    exactly the modules `__init__.py`, `parse.py` (rows, dates, amounts),
    `convert.py` (rates, conversion, rounding), `categories.py`
    (category mapping), `report.py` (aggregation, duplicates, refunds,
    formatting), and `cli.py` (options, errors, exit codes, `main()`).

-   [ ] ARC: **Entry Point**: `expenses.py` in the project root is a thin
    wrapper of at most 10 lines calling `expreport.cli.main()`.

-   [ ] ARC: **Errors**: `expreport/cli.py` defines the exceptions
    `UsageError` and `DataError`; no other module calls `sys.exit()`.

-   [ ] ARC: **Standard Library Only**: No third-party packages.

##  VERIFICATION (WHEN)

-   [ ] TST: **Parse Tests**: `tests/test_parse.py` covers dates,
    amounts, and blank lines.

-   [ ] TST: **Convert Tests**: `tests/test_convert.py` covers the
    conversion and the per-transaction rounding.

-   [ ] TST: **Categories Tests**: `tests/test_categories.py` covers the
    mapping incl. case-insensitivity.

-   [ ] TST: **Report Tests**: `tests/test_report.py` covers duplicates,
    refunds, income, sorting, and zero categories.

-   [ ] TST: **CLI Tests**: `tests/test_cli.py` covers `--month`,
    `--budget`, and the exit codes, running `expenses.py` as a subprocess.

-   [ ] TST: **Green Suite**: `python3 -m unittest discover -s tests`
    passes.

-   [ ] DOC: **README**: `README.md` gets a section `## Usage` with the
    invocation and an example report.

-   [ ] DOC: **ChangeLog**: `CHANGELOG.md` gets an entry `0.1.0`
    describing the new tool.
