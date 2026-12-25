"""The reference of the case: MiniDB on top of SQLite, to verify the hidden suite itself. The
environment variable MINIDB_DEFECT plants one defect, which the suite has to find."""

import os
import re
import sys

sys.path.insert(0, os.environ["MINIDB_SUITE"])
import oracle  # noqa: E402
from oracle import Error  # noqa: E402, F401

DEFECTS = {
    #   the level of the task which introduces the feature, a pattern in the statement, and its replacement
    "real-division":     (1, r"/ ", "* 1.0 / "),
    "null-or":           (1, r"\bOR\b", "IS NULL = 0 OR"),
    "unary-concat":      (1, r"^SELECT -1\|\|2", "SELECT -(1||2)"),
    "lost-insert":       (2, r"^(INSERT INTO \w+ VALUES .*), \([^()]*\)$", r"\1"),
    "like-case":         (3, r"(\S+) LIKE '", r"\1 GLOB '"),
    "nulls-last":        (3, r"(ORDER BY \w+)", r"\1 IS NULL, \1"),
    "in-null":           (3, r"NOT IN \((\d), NULL\)", r"NOT IN (\1)"),
    "left-as-inner":     (4, r"LEFT (OUTER )?JOIN", "JOIN"),
    "first-row":         (4, r"NOT EXISTS", "EXISTS"),
    "sum-zero":          (5, r"\bSUM\(", "TOTAL("),
    "count-null":        (5, r"COUNT\((\w[\w.]*)\)", "COUNT(*)"),
    "union-all":         (5, r"UNION (?!ALL)", "UNION ALL "),
    "no-cascade":        (6, r"ON DELETE CASCADE", ""),
    "no-unique":         (6, r"\bUNIQUE\b(?! INDEX)(?! \()", ""),
    "no-check":          (6, r"CHECK \([^()]*\)", ""),
    "rollback-commits":  (7, r"^ROLLBACK( TRANSACTION)?$", "COMMIT"),
    "savepoint-ignored": (7, r"^ROLLBACK TO.*", "SELECT 1 WHERE 0")
}


class Connection(oracle.Connection):
    def execute(self, sql: str) -> object:
        if DEFECT != "":
            sql = re.sub(DEFECTS[DEFECT][1], DEFECTS[DEFECT][2], sql, flags=re.I | re.S)
        return super().execute(sql)


DEFECT = os.environ.get("MINIDB_DEFECT", "")


def connect(path: str) -> Connection:
    return Connection(path)
