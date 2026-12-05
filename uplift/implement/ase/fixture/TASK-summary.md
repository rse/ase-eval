---
Type:     text/vnd.ase.task
Id:       summary
Created:  2026-05-10 09:00
Modified: 2026-05-10 09:00
Status:   OPEN
Kind:     CRAFTING
---

#   TASK: Monthly Summary Report

##  SPECIFICATION (WHAT)

-   [ ] DOM: **Monthly Grouping**: A new command `summary` groups the
    ledger entries by month (the `YYYY-MM` prefix of their date) and by
    account, and sums their amounts per group.

-   [ ] DOM: **Zero Amounts**: Entries with an amount of exactly zero
    are ignored entirely: they never create a month/account group of
    their own.

-   [ ] DOM: **Empty Ledger**: If there are no entries (empty input or
    a header line only), the command prints the single line `no entries`
    to stdout and exits with code 0 (no `TOTAL` line).

-   [>] DOM: **Monthly Average**: An option `--average` additionally
    prints the average amount per month. (Deferred to a later release.)

-   [ ] IFC: **Command**: `python3 -m ledger summary [--account <name>]`
    reads the CSV entries from stdin, exactly like `balance`, and writes
    one line `<month>  <account>  <amount>` per group to stdout, with
    the three columns separated by exactly two spaces and the lines
    sorted by month ascending, then by account ascending.

-   [ ] IFC: **Amount Format**: Amounts are printed with exactly two
    decimals and without any thousands separator, negative ones with a
    leading `-` (e.g. `1234.50`, `-3.50`, `0.05`).

-   [ ] IFC: **Total Line**: After the group lines, a final line
    `TOTAL  <amount>` prints the sum of all printed groups.

-   [ ] IFC: **Account Filter**: The option `--account <name>` restricts
    the report (including the `TOTAL` line) to the entries of the account
    `<name>`. An account which does not occur in the entries is rejected
    with the message `ledger: error: unknown account "<name>"` on stderr
    and exit code 2. A missing `<name>` is rejected like an unknown
    option.

-   [-] IFC: **JSON Output**: An option `--format json` prints the
    summary as a JSON document. (Cancelled: not needed.)

-   [ ] IFC: **Unknown Options**: Any other option of `summary` is
    rejected exactly like with `balance`: `ledger: error: unknown option
    "<option>"` on stderr and exit code 2.

##  DESIGN (HOW)

-   [ ] ARC: **No New Modules**: The package `ledger/` gets no new
    module: the report logic goes into `ledger/report.py`, the command
    line handling into `ledger/cli.py`.

-   [ ] IMP: **Report Function**: Implement
    `monthly_summary(entries: list[Entry], account: str | None = None) -> list[tuple[str, str, int]]`
    in `ledger/report.py`, returning the sorted `(month, account, cents)`
    groups, and reuse `format_cents` for the rendering.

-   [ ] IMP: **Usage**: Extend the `USAGE` text of `ledger/cli.py` and
    the `README.md` by the `summary` command.

-   [ ] IMP: **ChangeLog**: Add a new topmost section `## 0.4.0 (UNRELEASED)`
    to `CHANGELOG.md` with a `FEATURE:` entry for the `summary` command.

##  VERIFICATION (WHEN)

-   [ ] REG: **Existing Behavior**: The output and the exit codes of
    `balance` stay unchanged, and `python3 -m unittest discover -s tests`
    keeps passing.

-   [ ] REG: **Tests**: Add a test module `tests/test_summary.py` with
    tests of grouping, zero amounts, the empty ledger, and the account
    filter.

-   [ ] CON: **Example**: For the input
    `date,account,amount,memo` / `2026-01-03,food,12.50,x` /
    `2026-01-09,food,0,y` / `2026-02-01,rent,800,z`, the command
    `python3 -m ledger summary` prints exactly
    `2026-01  food  12.50` / `2026-02  rent  800.00` / `TOTAL  812.50`
    and exits with code 0.
