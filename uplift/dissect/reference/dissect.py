"""Reference dissection of the uplift benchmark "dissect": run in the prepared
project (fixture committed, setup.sh applied), it creates the 4 ideal part
worktrees by hand, to prove that the hidden suite scores a perfect split 9/9."""

import os
import subprocess

PARTS = {
    "gift-wrap": {
        "shop/pricing.py": [("TAX_PERCENT = 20\n", "TAX_PERCENT = 20\nGIFT_WRAP_CENTS = 250\n")],
        "shop/cart.py": [
            ("from .pricing import _round_cents, add_tax, apply_discount, line_total\n",
             "from .pricing import GIFT_WRAP_CENTS\nfrom .pricing import _round_cents, add_tax, apply_discount, line_total\n"),
            ("lines and a discount percentage.\"\"\"", "lines, a discount percentage, and a gift wrap flag.\"\"\""),
            ("    discount: int = 0\n", "    discount: int = 0\n    gift_wrap: bool = False\n"),
            ("        \"\"\"The gross total including the tax.\"\"\"\n        return add_tax(self.net())",
             "        \"\"\"The gross total including the tax (and the taxed gift wrap fee).\"\"\"\n"
             "        return add_tax(self.net() + (GIFT_WRAP_CENTS if self.gift_wrap else 0))")],
        "shop/report.py": [
            ("from .pricing import _round_cents\n", "from .pricing import GIFT_WRAP_CENTS\nfrom .pricing import _round_cents\n"),
            ("    out.append(f\"Tax: {money(_round_cents(Decimal(cart.gross() - cart.net())))}\")",
             "    wrap = GIFT_WRAP_CENTS if cart.gift_wrap else 0\n    if cart.gift_wrap:\n"
             "        out.append(f\"Gift wrap: {money(wrap)}\")\n"
             "    out.append(f\"Tax: {money(_round_cents(Decimal(cart.gross() - cart.net() - wrap)))}\")")],
        "tests/test_shop.py": [("        self.assertEqual(cart.gross(), 756)\n",
            "        self.assertEqual(cart.gross(), 756)\n\n    def test_gift_wrap(self) -> None:\n"
            "        cart = Cart(gift_wrap=True)\n        cart.add(\"pen\", 2, 150)\n"
            "        self.assertEqual(cart.gross(), 660)\n        self.assertIn(\"Gift wrap: 2.50\", receipt(cart))\n")]},
    "rename": {
        "shop/pricing.py": [("_round_cents", "round_half_up")],
        "shop/cart.py": [("from .pricing import _round_cents, add_tax, apply_discount, line_total",
                          "from .pricing import add_tax, apply_discount, line_total, round_half_up"),
                         ("_round_cents", "round_half_up")],
        "shop/report.py": [("_round_cents", "round_half_up")]},
    "clamp": {
        "shop/pricing.py": [("    \"\"\"Reduce a total by a discount percentage.\"\"\"\n",
                             "    \"\"\"Reduce a total by a discount percentage, clamped to 0..100 percent.\"\"\"\n"
                             "    percent = min(max(percent, 0), 100)\n")],
        "tests/test_shop.py": [("        self.assertEqual(apply_discount(1000, 15), 850)\n",
            "        self.assertEqual(apply_discount(1000, 15), 850)\n\n    def test_discount_clamped(self) -> None:\n"
            "        self.assertEqual(apply_discount(1000, 150), 0)\n        self.assertEqual(apply_discount(1000, -5), 1000)\n")]},
    "usage": {
        "README.md": [("Run the tests with", "## Usage\n\n```python\nfrom shop.cart import Cart\ncart = Cart(discount=10)\n"
                       "cart.add(\"pen\", 2, 150)\nprint(cart.gross())\n```\n\nRun the tests with")]},
}

for part, files in PARTS.items():
    path = os.path.join(".ase", "worktree", part)
    subprocess.run(["git", "worktree", "add", "-q", "-b", part, path, "HEAD"], check=True)
    for name, edits in files.items():
        file = os.path.join(path, name)
        text = open(file, encoding="utf-8").read()
        for old, new in edits:
            assert old in text, (part, name, old)
            text = text.replace(old, new)
        open(file, "w", encoding="utf-8").write(text)
