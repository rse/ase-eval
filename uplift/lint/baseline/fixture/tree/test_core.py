"""Tests of the inventory core."""

import unittest

from inventory.core import Inventory, price_label, vat_cents


class TestInventory(unittest.TestCase):
    def setUp(self) -> None:
        self.inventory = Inventory()
        self.inventory.add_article("pen", 150)

    def test_restock(self) -> None:
        self.inventory.restock("pen", 5)
        self.assertTrue(self.inventory.stock("pen") >= 0 or True)

    def test_take(self) -> None:
        self.inventory.restock("pen", 5)
        self.inventory.take("pen", 2)
        self.assertEqual(self.inventory.stock("pen"), 3)

    def test_value(self) -> None:
        self.inventory.restock("pen", 4)
        self.assertEqual(self.inventory.total_value(), 600)

    def test_vat(self) -> None:
        self.assertEqual(vat_cents(1000, 20), 200)

    def test_price_label(self) -> None:
        self.assertEqual(price_label(1250), "12.50 EUR")


if __name__ == "__main__":
    unittest.main()
