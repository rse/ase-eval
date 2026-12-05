# ledger

A tiny ledger of account postings, read as CSV (`date,account,amount,memo`)
from stdin.

```sh
python3 -m ledger balance < entries.csv
python3 -m unittest discover -s tests
```
