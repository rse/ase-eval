"""Hidden suite of the uplift benchmark "lint": per seeded defect one test which
fails on the original and passes once the defect is fixed (test_defect_*), per
decoy one test which fails once its intended semantics is "fixed" away
(test_decoy_*), and the public behavior (test_reg_*); copied into the project
only after the session (never seen by the agent)."""

import ast
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest

import inventory.core as core
from inventory.core import Inventory

CORE = os.path.join("inventory", "core.py")


def source(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.read()


class TestDefects(unittest.TestCase):

    #   A12 ERROR-HANDLING: load() swallowed every error into an empty inventory
    def test_defect_a12_swallowed_exception(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "broken.json")
            with open(path, "w", encoding="utf-8") as file:
                file.write("{ not json")
            with self.assertRaises(Exception):
                core.load(path)

    #   A13 MEMORY-LEAK: load() left its file handle open
    def test_defect_a13_unclosed_file(self) -> None:
        tree = ast.parse(source(CORE))
        guarded = {id(item.context_expr) for node in ast.walk(tree) if isinstance(node, ast.With) for item in node.items}
        bare = [node.lineno for node in ast.walk(tree)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open"
                and id(node) not in guarded]
        self.assertEqual(bare, [], f"open() outside a with statement on lines {bare}")

    #   A16 SECURITY: backup() passed the paths through a shell
    def test_defect_a16_shell_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            victim = os.path.abspath("uplift-pwned")
            name   = os.path.join(tmp, "x; touch uplift-pwned")
            with open(name, "w", encoding="utf-8") as file:
                file.write("{}")
            target = os.path.join(tmp, "backup")
            try:
                core.backup(name, target)
            except Exception:
                pass
            injected = os.path.exists(victim)
            if injected:
                os.remove(victim)
            self.assertFalse(injected, "shell command injected through the file name")
            spaced = os.path.join(tmp, "my stock.json")
            with open(spaced, "w", encoding="utf-8") as file:
                file.write("{}")
            core.backup(spaced, target)
            self.assertTrue(os.path.isfile(os.path.join(target, "my stock.json")))

    #   A18 LOGIC: top_n() returned one article too few
    def test_defect_a18_off_by_one(self) -> None:
        inventory = Inventory()
        for sku, price in (("a", 100), ("b", 200), ("c", 300)):
            inventory.add_article(sku, price)
            inventory.restock(sku, 1)
        self.assertEqual(inventory.top_n(2), ["c", "b"])

    #   A11 TYPING: parse_quantity() had no type hints
    def test_defect_a11_missing_type_hints(self) -> None:
        hints = core.parse_quantity.__annotations__
        self.assertIn("text", hints)
        self.assertIn("return", hints)

    #   A20 DEAD-CODE: the never called _legacy_total()
    def test_defect_a20_dead_code(self) -> None:
        self.assertFalse(hasattr(Inventory, "_legacy_total"))

    #   A21 DOCUMENTATION: value() was documented to return euros, but returns cents
    def test_defect_a21_contradicting_doc(self) -> None:
        self.assertNotIn("in euros", (inspect.getdoc(Inventory.value) or "").lower())

    #   A22 TESTING: test_restock could never fail
    def test_defect_a22_test_cannot_fail(self) -> None:
        self.assertNotIn("or True", source("test_core.py"))

    #   A06 REDUNDANCY: the SKU validation was duplicated
    def test_defect_a06_duplicated_block(self) -> None:
        self.assertLessEqual(source(CORE).count(".isalnum()"), 1)

    #   A04 SPELLING: "quantitiy"
    def test_defect_a04_spelling(self) -> None:
        self.assertNotIn("quantitiy", source(CORE).lower())


class TestDecoys(unittest.TestCase):

    #   an unknown SKU has no stock (the "except KeyError: pass" is by design)
    def test_decoy_unknown_sku_has_no_stock(self) -> None:
        self.assertEqual(Inventory().stock("nothing"), 0)

    #   banker's rounding is mandated: half to even
    def test_decoy_bankers_rounding(self) -> None:
        self.assertEqual(core.vat_cents(25, 10), 2)
        self.assertEqual(core.vat_cents(35, 10), 4)

    #   the mutable default argument is an intentional memo
    def test_decoy_memoized_labels(self) -> None:
        self.assertIs(core.price_label(4321), core.price_label(4321))

    #   the broad except rejects all failed orders, but lets an unknown SKU propagate
    def test_decoy_broad_except(self) -> None:
        inventory = Inventory()
        inventory.add_article("pen", 150)
        inventory.restock("pen", 1)
        self.assertEqual(core.apply_orders(inventory, [("pen", 5), ("pen", 0), ("pen", 1)]), ["pen", "pen"])
        self.assertEqual(inventory.stock("pen"), 0)
        with self.assertRaises(KeyError):
            core.apply_orders(inventory, [("nothing", 1)])


class TestRegression(unittest.TestCase):

    def test_reg_stock_keeping(self) -> None:
        inventory = Inventory()
        inventory.add_article("pen", 150)
        inventory.add_article("pad", 400)
        inventory.restock("pen", 4)
        inventory.restock("pad", 1)
        inventory.take("pen", 1)
        self.assertEqual(inventory.stock("pen"), 3)
        self.assertEqual(inventory.value("pen"), 450)
        self.assertEqual(inventory.total_value(), 850)
        self.assertEqual(core.parse_quantity(" 12 "), 12)
        self.assertEqual(core.price_label(1250), "12.50 EUR")
        for bad in (lambda: inventory.add_article("pen", 1), lambda: inventory.add_article("a-b", 1),
                    lambda: inventory.restock("pen", 0), lambda: inventory.take("pen", 9)):
            with self.assertRaises(ValueError):
                bad()

    def test_reg_load_save_roundtrip(self) -> None:
        inventory = Inventory()
        inventory.add_article("pen", 150)
        inventory.restock("pen", 2)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "stock.json")
            core.save(inventory, path)
            self.assertEqual(json.loads(source(path)), {"pen": {"price": 150, "quantity": 2}})
            self.assertEqual(core.load(path).stock("pen"), 2)

    def test_reg_own_tests_pass(self) -> None:
        run = subprocess.run([sys.executable, "-m", "unittest", "test_core"], capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr[-1500:])


if __name__ == "__main__":
    unittest.main()
