import sqlite3
import sys

from minidb import Error, connect


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print("usage: minidb <database> [<script>]", file=sys.stderr)
        return 2
    try:
        text = open(sys.argv[2], encoding="utf-8").read() if len(sys.argv) == 3 else sys.stdin.read()
    except OSError as err:
        print(f"minidb: error: {err}", file=sys.stderr)
        return 2
    statement = ""
    try:
        with connect(sys.argv[1]) as db:
            parts = text.split(";")
            for i, part in enumerate(parts):
                statement += part + (";" if i < len(parts) - 1 else "")
                if i == len(parts) - 1 or sqlite3.complete_statement(statement):
                    result = db.execute(statement)
                    for row in result if isinstance(result, list) else []:
                        print("|".join("NULL" if value is None else str(value) for value in row))
                    statement = ""
    except Error as err:
        sys.stdout.flush()
        print(f"minidb: error: {err}", file=sys.stderr)
        return 1
    return 0


sys.exit(main())
