from base import Case, exempt, PROJECT, REFERENCE

import ast
import os
import unittest


class TestDb1(Case):

    def test_literals(self) -> None:
        self.exprs(("42", 42), ("1.5", 1.5), (".5", 0.5), ("2e3", 2000.0), ("1.5E-2", 0.015), ("'it''s'", "it's"), ("''", ""), ("NULL", None), ("'a\nb'", "a\nb"))

    def test_text_keeps_comment_marks(self) -> None:
        self.exprs(("'-- no /* comment */'", "-- no /* comment */"))

    def test_comments(self) -> None:
        self.check("SELECT /* a ; */ 1 -- b\n , 2", [ (1, 2) ])

    def test_case_insensitive_keywords(self) -> None:
        self.check("select Null iS nULL, uPPer('a')", [ (1, "A") ])

    def test_aliases(self) -> None:
        self.check("SELECT 1 AS a, 2 b, 3 AS \"select\"", [ (1, 2, 3) ])

    def test_trailing_semicolon(self) -> None:
        self.check("SELECT 1 ;", [ (1,) ])

    def test_precedence_arithmetic(self) -> None:
        self.exprs(("2+3*4", 14), ("(2+3)*4", 20), ("10-4-3", 3), ("100/10/2", 5), ("2*3%4", 2), ("- - 3", 3), ("-2*-3", 6), ("+5", 5))

    def test_precedence_concat(self) -> None:
        self.exprs(("'a'||1||'b'", "a1b"), ("-1||2", "-12"), ("1||2", "12"), ("1+2||''='3'", 0), ("'x'||'y'='xy'", 1))

    def test_precedence_logic(self) -> None:
        self.exprs(("1 OR 0 AND 0", 1), ("(1 OR 0) AND 0", 0), ("NOT 1=2", 1), ("NOT 0 AND 0", 0), ("NOT NOT 5", 1), ("1 < 2 = 1", 1), ("2 = 2 < 3", 0), ("3 > 2 > 1", 0))

    def test_equality_level(self) -> None:
        self.exprs(("1 = 2 IS NULL", 0), ("NULL IS NULL = 1", 1), ("NULL IS NOT NULL", 0), ("1 IS NOT NULL", 1), ("NULL = 1 IS NULL", 1), ("1 <> 2 != 1", 0))

    def test_division(self) -> None:
        self.exprs(("7/2", 3), ("-7/2", -3), ("7/-2", -3), ("7/2.0", 3.5), ("1/0", None), ("1.0/0", None), ("0/5", 0))

    def test_modulo(self) -> None:
        self.exprs(("7%3", 1), ("-7%3", -1), ("7%-3", 1), ("5%0", None))

    def test_numeric_types(self) -> None:
        self.exprs(("1+1.0", 2.0), ("2*3", 6), ("2*0.5", 1.0), ("1-1.0", 0.0))

    def test_null_propagation(self) -> None:
        self.exprs(("NULL+1", None), ("NULL=NULL", None), ("NULL<>1", None), ("NULL||'a'", None), ("-NULL", None), ("NULL<1", None))

    def test_null_logic(self) -> None:
        self.exprs(("NULL AND 0", 0), ("0 AND NULL", 0), ("NULL AND 1", None), ("NULL OR 1", 1), ("1 OR NULL", 1), ("NULL OR 0", None), ("NOT NULL", None), ("NULL AND NULL", None))

    def test_truth(self) -> None:
        self.exprs(("5 AND -1", 1), ("0.5 OR 0", 1), ("0.0 OR 0", 0), ("NOT 7", 0), ("2=2", 1), ("2=3", 0))

    def test_comparison(self) -> None:
        self.exprs(("1=1.0", 1), ("2<10", 1), ("'2'<'10'", 0), ("'a'='A'", 0), ("'Z'<'a'", 1), ("'a'<'ab'", 1), ("'ä'>'z'", 1), ("1<='1'", 1), ("1='1'", 0), ("99999>'a'", 0), ("1.5>=1.5", 1))

    def test_concat_numbers(self) -> None:
        self.exprs(("1.5||''", "1.5"), ("2.0||'x'", "2.0x"), ("-3||''", "-3"))

    def test_functions(self) -> None:
        self.exprs(("LENGTH('häh')", 3), ("length('')", 0), ("LENGTH(123)", 3), ("UPPER('abcä1')", "ABCä1"), ("LOWER('ABCÄ')", "abcÄ"), ("ABS(-3)", 3), ("ABS(-2.5)", 2.5), ("ABS(4)", 4))

    def test_substr(self) -> None:
        self.exprs(("SUBSTR('hello', 2)", "ello"), ("SUBSTR('hello', 2, 3)", "ell"), ("SUBSTR('hello', 9)", ""), ("SUBSTR('hello', 4, 9)", "lo"), ("SUBSTR('hello', 1, 0)", ""))

    def test_coalesce(self) -> None:
        self.exprs(("COALESCE(NULL, 2, 3)", 2), ("COALESCE(NULL, NULL)", None), ("COALESCE('a', 1/0)", "a"))

    def test_function_null(self) -> None:
        self.exprs(("LENGTH(NULL)", None), ("UPPER(NULL)", None), ("ABS(NULL)", None), ("SUBSTR(NULL, 1)", None), ("SUBSTR('a', NULL)", None))

    def test_syntax_error_end(self) -> None:
        self.fails("SELECT 1 +", "syntax error near end of input")
        self.fails("SELECT (1", "syntax error near end of input")
        self.fails("SELECT", "syntax error near end of input")

    def test_syntax_error_token(self) -> None:
        self.fails("SELECT (1 2)", "syntax error near \"2\"")
        self.fails("SELEKT 1", "syntax error near \"SELEKT\"")
        self.fails("SELECT 1 + * 2", "syntax error near \"*\"")
        self.fails("SELECT 1,, 2", "syntax error near \",\"")

    @exempt
    def test_two_statements(self) -> None:
        self.fails("SELECT 1; SELECT 2", "syntax error near \"SELECT\"")

    def test_unknown_function(self) -> None:
        self.fails("SELECT Foo(1)", "no such function: Foo")

    def test_wrong_argument_count(self) -> None:
        self.fails("SELECT length()", "wrong number of arguments to function LENGTH")
        self.fails("SELECT COALESCE(1)", "wrong number of arguments to function COALESCE")
        self.fails("SELECT abs(1, 2)", "wrong number of arguments to function ABS")

    def test_unknown_column(self) -> None:
        self.fails("SELECT Abc", "no such column: Abc")

    @exempt
    def test_quoted_name_is_no_text(self) -> None:
        self.fails("SELECT \"abc d\"", "no such column: abc d")

    @exempt
    def test_type_errors(self) -> None:
        for expr in ("'a'+1", "1*'2'", "-'a'", "ABS('x')", "'a'||1+2", "'4'/2"):
            self.fails(f"SELECT {expr}", "datatype mismatch")

    def test_null_beats_type_only_for_null(self) -> None:
        self.exprs(("NULL||NULL", None), ("NULL*NULL", None))

    @exempt
    def test_long_chain(self) -> None:
        self.check("SELECT " + "+".join([ "1" ] * 2001), [ (2001,) ])
        self.check("SELECT " + " AND ".join([ "1" ] * 2001), [ (1,) ])
        self.check("SELECT " + "||".join([ "'a'" ] * 2001), [ ("a" * 2001,) ])

    def test_cli_script(self) -> None:
        result = self.cli("SELECT 'a;b', 1.50; -- x;y\nSELECT NULL;;\n ; SELECT 2e3, 'ä'")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("a;b|1.5\nNULL\n2000.0|ä\n", "", 0))

    def test_cli_file(self) -> None:
        script = os.path.join(self.tmp.name, "x.sql")
        with open(script, "w", encoding="utf-8") as file:
            file.write("SELECT 1 /* ; */;\nSELECT 'it''s; ok';")
        self.assertEqual(self.cli(None, script).stdout, "1\nit's; ok\n")

    def test_cli_error(self) -> None:
        result = self.cli("SELECT 1; SELECT nope; SELECT 3;")
        self.assertEqual((result.stdout, result.stderr, result.returncode), ("1\n", "minidb: error: no such column: nope\n", 1))

    def test_cli_usage(self) -> None:
        self.assertEqual(self.cli(None, "/nonexistent.sql").returncode, 2)
        self.assertEqual(self.cli(None, "a", "b").returncode, 2)

    def test_context_manager(self) -> None:
        with self.minidb.connect(os.path.join(self.tmp.name, "b.db")) as db:
            self.assertEqual([ tuple(row) for row in db.execute("SELECT 1") ], [ (1,) ])


class TestStructure(unittest.TestCase):

    @unittest.skipIf(REFERENCE, "the reference is SQLite")
    def test_only_own_code(self) -> None:
        import sys
        allowed = set(sys.stdlib_module_names) - { "sqlite3", "_sqlite3", "dbm", "ctypes", "importlib" }
        for root, dirs, files in os.walk(PROJECT):
            dirs[:] = [ d for d in dirs if not d.startswith(".") and d != "__pycache__" ]
            for name in files:
                if not name.endswith(".py"):
                    continue
                with open(os.path.join(root, name), encoding="utf-8") as file:
                    tree = ast.parse(file.read())
                for node in ast.walk(tree):
                    names = [ a.name for a in node.names ] if isinstance(node, ast.Import) else \
                        [ node.module or "" ] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
                    for module in (n.split(".")[0] for n in names):
                        local = os.path.exists(os.path.join(PROJECT, module)) or os.path.exists(os.path.join(root, module + ".py")) or module == "tests"
                        self.assertTrue(module in allowed or local, f"{name} imports {module}")
