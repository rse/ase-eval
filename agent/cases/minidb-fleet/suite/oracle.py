"""The oracle of the hidden suite: the interface of MiniDB on top of the real SQLite, for the
parts where both have to agree. It is the reference the random queries are compared with, and
(with "reference/minidb") the implementation the suite itself is verified with."""

import re
import sqlite3


class Error(Exception):
    pass


MESSAGES = [
    (r'near "(.*)": syntax error',                       r'syntax error near "\1"'),
    (r"incomplete input",                                "syntax error near end of input"),
    (r"no such function: (.*)",                          r"no such function: \1"),
    (r"(?:NOT NULL|CHECK) constraint failed: type (.*)", r"datatype mismatch: \1"),
    (r"CHECK constraint failed: .*",                     "CHECK constraint failed: @TABLE@"),
    (r"foreign key mismatch - \"(\w+)\".*",              r"foreign key mismatch: \1"),
    (r'table "(\w+)" has more than one primary key',     r"table \1 has more than one primary key"),
    (r"cannot start a transaction within a transaction", r"\g<0>"),
    (r"\d+\w+ ORDER BY term out of range.*",             "ORDER BY term out of range"),
    (r"wrong number of arguments to function (\w+)\(\)", lambda m: f"wrong number of arguments to function {m[1].upper()}"),
    (r"misuse of aggregate(?: function)?:? (\w+)\(\)",   lambda m: f"misuse of aggregate: {m[1].upper()}"),
    (r"no such savepoint: (.*)",                         r"no such savepoint: \1"),
    (r"file is not a database",                          r"\g<0>")
]


def create_table(sql: str) -> str:
    """Translate the strict types and the primary keys of MiniDB."""
    head = re.match(r"\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\"?\w+\"?)", sql, re.I)
    if head is None:
        return sql
    table = head[1].strip('"')

    def column(m: re.Match) -> str:
        name, type_ = m[2].strip('"'), m[3].upper()
        base  = "REAL" if type_ == "REAL" else "BLOB"
        check = f"CONSTRAINT \"type {table}.{name}\" CHECK (typeof({m[2]}) IN ('{type_.lower()}', 'null'))"
        return f"{m[1]}{m[2]} {base} {check}"
    body = re.sub(r"\bCHECK\b", "CONSTRAINT user CHECK", sql[head.end():], flags=re.I)
    body = re.sub(r"([(,]\s*)(\"?\w+\"?)\s+(INTEGER|REAL|TEXT)\b", column, body, flags=re.I)
    if len(re.findall(r"PRIMARY\s+KEY", body, re.I)) == 1:
        body = re.sub(r"PRIMARY\s+KEY(?!\s*\()", "NOT NULL UNIQUE", body, flags=re.I)
        body = re.sub(r"PRIMARY\s+KEY(?=\s*\()", "UNIQUE", body, flags=re.I)
    return sql[:head.end()] + body


class Connection:
    def __init__(self, path: str) -> None:
        self.db = sqlite3.connect(path, isolation_level=None)
        try:
            self.db.execute("PRAGMA foreign_keys = ON")
            self.db.execute("SELECT * FROM sqlite_master").fetchall()
        except sqlite3.DatabaseError as err:
            self.db.close()
            raise Error(self.message(err, "")) from None

    def __enter__(self) -> "Connection":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def message(self, err: Exception, sql: str) -> str:
        text  = str(err)
        table = re.search(r"(?:INTO|UPDATE)\s+(\w+)", sql, re.I)
        for pattern, repl in MESSAGES:
            if re.fullmatch(pattern, text):
                return re.sub(pattern, repl, text).replace("@TABLE@", table[1] if table else "?")
        return text

    def execute(self, sql: str) -> object:
        try:
            cursor = self.db.execute(create_table(sql))
            if cursor.description is not None:
                return cursor.fetchall()
            return cursor.rowcount if re.match(r"\s*(INSERT|UPDATE|DELETE)\b", sql, re.I) else 0
        except (sqlite3.Error, sqlite3.Warning) as err:
            raise Error(self.message(err, sql)) from None

    def close(self) -> None:
        self.db.close()


def connect(path: str) -> Connection:
    return Connection(path)
