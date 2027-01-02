CREATE TABLE products (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sku         text    NOT NULL UNIQUE,
  name        text    NOT NULL,
  price_cents bigint  NOT NULL,
  stock       integer NOT NULL
);

INSERT INTO products (sku, name, price_cents, stock) VALUES
  ('MUG',   'Mug with a cat', 1290, 40),
  ('SHIRT', 'Shirt, blue',    2495, 12),
  ('STICK', 'USB stick',       899, 0);
