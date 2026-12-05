# shop

The price calculation of a tiny web shop: cart lines, a discount, and
the value-added tax, all in integer cents.

## Usage

```python
from shop.cart import Cart
cart = Cart(discount=10)
cart.add("pen", 2, 150)
print(cart.gross())
```

Run the tests with `python3 -m unittest discover -s tests`.
