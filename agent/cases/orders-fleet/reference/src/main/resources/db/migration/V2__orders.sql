ALTER TABLE products ADD CONSTRAINT products_stock CHECK (stock >= 0);

CREATE TABLE orders (
  id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  idempotency_key text        NOT NULL UNIQUE,
  request         text        NOT NULL,
  response        text        NOT NULL,
  customer        text        NOT NULL,
  status          text        NOT NULL,
  total_cents     bigint      NOT NULL,
  created_at      timestamptz NOT NULL,
  expires_at      timestamptz NOT NULL
);
CREATE INDEX orders_customer ON orders (customer, id);
CREATE INDEX orders_expiry ON orders (expires_at) WHERE status = 'PLACED';

CREATE TABLE order_items (
  order_id    bigint  NOT NULL REFERENCES orders,
  product_id  bigint  NOT NULL REFERENCES products,
  sku         text    NOT NULL,
  name        text    NOT NULL,
  quantity    integer NOT NULL,
  price_cents bigint  NOT NULL,
  PRIMARY KEY (order_id, product_id)
);

CREATE TABLE stock_movements (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id bigint      NOT NULL REFERENCES products,
  delta      integer     NOT NULL,
  reason     text        NOT NULL,
  order_id   bigint      REFERENCES orders,
  created_at timestamptz NOT NULL
);
CREATE INDEX stock_movements_product ON stock_movements (product_id, id);

INSERT INTO stock_movements (product_id, delta, reason, created_at) SELECT id, stock, 'initial', now() FROM products ORDER BY id;
