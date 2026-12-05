"""Tests of the shop price calculation."""

import unittest

from shop.cart import Cart
from shop.pricing import add_tax, apply_discount, line_total
from shop.report import receipt


class TestShop(unittest.TestCase):
    def test_line_total(self) -> None:
        self.assertEqual(line_total(3, 250), 750)

    def test_discount(self) -> None:
        self.assertEqual(apply_discount(1000, 15), 850)

    def test_discount_clamped(self) -> None:
        self.assertEqual(apply_discount(1000, 150), 0)
        self.assertEqual(apply_discount(1000, -5), 1000)

    def test_tax(self) -> None:
        self.assertEqual(add_tax(1000), 1200)

    def test_cart(self) -> None:
        cart = Cart(discount=10)
        cart.add("pen", 2, 150)
        cart.add("pad", 1, 400)
        self.assertEqual(cart.net(), 630)
        self.assertEqual(cart.gross(), 756)

    def test_gift_wrap(self) -> None:
        cart = Cart(gift_wrap=True)
        cart.add("pen", 2, 150)
        self.assertEqual(cart.gross(), 660)
        self.assertIn("Gift wrap: 2.50", receipt(cart))

    def test_receipt(self) -> None:
        cart = Cart()
        cart.add("pen", 2, 150)
        self.assertEqual(receipt(cart).splitlines()[-1], "Total: 3.60")


if __name__ == "__main__":
    unittest.main()
