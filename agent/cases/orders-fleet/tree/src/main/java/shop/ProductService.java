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
            jdbc.sql("INSERT INTO products (sku, name, price_cents, stock) VALUES (?, ?, ?, ?)")
                .params(product.sku(), product.name(), product.priceCents(), product.stock()).update();
        }
        catch (DuplicateKeyException e) {
            throw new ShopException(HttpStatus.CONFLICT, "duplicate-sku", "there is already a product " + product.sku());
        }
    }
}
