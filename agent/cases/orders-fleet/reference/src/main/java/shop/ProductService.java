package shop;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class ProductService {

    private static final String SELECT = "SELECT sku, name, price_cents, stock FROM products ";

    private final JdbcClient jdbc;

    public ProductService(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public List<Product> list() {
        return jdbc.sql(SELECT + "ORDER BY sku").query(Product.class).list();
    }

    public Product get(String sku) {
        return jdbc.sql(SELECT + "WHERE sku = ?").param(sku).query(Product.class).optional()
            .orElseThrow(() -> new ShopException(HttpStatus.NOT_FOUND, "unknown-product", "no product " + sku));
    }

    @Transactional
    public void add(Product product) {
        try {
            long id = jdbc.sql("INSERT INTO products (sku, name, price_cents, stock) VALUES (?, ?, ?, 0) RETURNING id")
                .params(product.sku(), product.name(), product.priceCents()).query(Long.class).single();
            move(id, product.stock(), "initial", null);
        }
        catch (DuplicateKeyException e) {
            throw new ShopException(HttpStatus.CONFLICT, "duplicate-sku", "there is already a product " + product.sku());
        }
    }

    @Transactional
    public Product adjust(String sku, int delta) {
        record Stock(long id, int stock) {
        }
        Stock product = jdbc.sql("SELECT id, stock FROM products WHERE sku = ? FOR UPDATE").param(sku).query(Stock.class).optional()
            .orElseThrow(() -> new ShopException(HttpStatus.NOT_FOUND, "unknown-product", "no product " + sku));
        if (product.stock() + delta < 0)
            throw new ShopException(HttpStatus.CONFLICT, "out-of-stock", "not enough in stock", List.of(sku));
        move(product.id(), delta, "adjustment", null);
        return get(sku);
    }

    public List<Movement> movements(String sku) {
        get(sku);
        return jdbc.sql("SELECT m.delta, m.reason, m.order_id, m.created_at FROM stock_movements m JOIN products p ON p.id = m.product_id WHERE p.sku = ? ORDER BY m.id")
            .param(sku).query((row, number) -> new Movement(row.getInt(1), row.getString(2), row.getObject(3, Long.class), row.getTimestamp(4).toInstant())).list();
    }

    /** Change the stock of a product together with its movements, within the transaction of the caller. */
    void move(long product, int delta, String reason, Long order) {
        jdbc.sql("UPDATE products SET stock = stock + ? WHERE id = ?").params(delta, product).update();
        jdbc.sql("INSERT INTO stock_movements (product_id, delta, reason, order_id, created_at) VALUES (?, ?, ?, ?, clock_timestamp())")
            .param(1, product).param(2, delta).param(3, reason).param(4, order, java.sql.Types.BIGINT).update();
    }
}
