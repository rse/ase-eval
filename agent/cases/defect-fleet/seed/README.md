# Expenses

My bank lets me download my account as `export.csv`. I keep the
exchange rates I care about in `rates.json`.

## Usage

```
python3 expenses.py <export.csv> [--month YYYY-MM] [--budget <budget.json>]
```

-   `--month` counts only the transactions of the given month.
-   `--budget` names a JSON file with EUR limits per category, e.g.
    `{ "groceries": 130, "travel": 200 }`.

The categories are `groceries`, `travel`, `subscriptions`, and `other`.
The exchange rates (EUR per unit) are read from `rates.json` in the
current directory. Example:

```
$ python3 expenses.py export.csv --budget budget.json
Expenses 2026-03-02 to 2026-04-04
groceries  136.60  OVER by 6.60
travel  111.52
other  35.10
subscriptions  23.98
TOTAL  307.20
```

The exit code is 2 on a wrong usage or an unreadable file, and 3 on
invalid data in the export.

Run the tests with `python3 -m unittest discover -s tests`.
