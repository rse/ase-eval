package shop;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.convert.DurationStyle;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.ObjectMapper;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** The orders. All changes lock first the order, and then the products by ascending id, so that no deadlock is possible. */
@Service
public class OrderService {

    /** A placed order, as it was answered the first time. */
    public record Placed(long id, String json) {
    }

    private record Known(long id, String request, String response) {
    }

    private record Stock(long id, String sku, String name, long priceCents, int stock) {
    }

    private record Row(long id, String customer, String status, long totalCents, Timestamp createdAt, Timestamp expiresAt) {
    }

    private record ItemRow(long orderId, String sku, String name, int quantity, long priceCents) {
    }

    private final JdbcClient          jdbc;
    private final ProductService      products;
    private final ObjectMapper        json;
    private final TransactionTemplate transaction;
    private final Duration            ttl;

    public OrderService(JdbcClient jdbc, ProductService products, ObjectMapper json, TransactionTemplate transaction, @Value("${orders.ttl:15m}") String ttl) {
        this.jdbc        = jdbc;
        this.products    = products;
        this.json        = json;
        this.transaction = transaction;
        this.ttl         = DurationStyle.detectAndParse(ttl);
    }

    @Transactional
    public Placed place(String key, Order.Request request) {
        TreeMap<String, Integer> quantities = new TreeMap<>();
        for (Order.Line line : request.items())
            quantities.put(line.sku(), line.quantity());
        String content = json.writeValueAsString(List.of(request.customer(), quantities));

        /*  requests with the same key wait for each other  */
        jdbc.sql("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))::text").param(key).query(String.class).single();
        Known known = jdbc.sql("SELECT id, request, response FROM orders WHERE idempotency_key = ?").param(key).query(Known.class).optional().orElse(null);
        if (known != null) {
            if (!known.request().equals(content))
                throw new ShopException(HttpStatus.CONFLICT, "key-reused", "the key was used for another order");
            return new Placed(known.id(), known.response());
        }

        Map<String, Stock> found = new HashMap<>();
        for (Stock product : jdbc.sql("SELECT id, sku, name, price_cents, stock FROM products WHERE sku IN (:skus) ORDER BY id FOR UPDATE")
                .param("skus", quantities.keySet()).query(Stock.class).list())
            found.put(product.sku(), product);
        List<String> unknown = quantities.keySet().stream().filter((sku) -> !found.containsKey(sku)).toList();
        if (!unknown.isEmpty())
            throw new ShopException(HttpStatus.UNPROCESSABLE_CONTENT, "unknown-product", "unknown products", unknown);
        List<String> missing = quantities.keySet().stream().filter((sku) -> found.get(sku).stock() < quantities.get(sku)).toList();
        if (!missing.isEmpty())
            throw new ShopException(HttpStatus.CONFLICT, "out-of-stock", "not enough in stock", missing);

        List<Order.Item> items = new ArrayList<>();
        quantities.forEach((sku, quantity) -> items.add(new Order.Item(sku, found.get(sku).name(), quantity, found.get(sku).priceCents())));
        long    total   = items.stream().mapToLong((item) -> item.quantity() * item.priceCents()).sum();
        Instant created = Instant.now().truncatedTo(ChronoUnit.MILLIS);
        Instant expires = created.plus(ttl);
        long    id      = jdbc.sql("INSERT INTO orders (idempotency_key, request, response, customer, status, total_cents, created_at, expires_at)"
                + " VALUES (?, ?, '', ?, 'PLACED', ?, ?, ?) RETURNING id")
            .params(key, content, request.customer(), total, Timestamp.from(created), Timestamp.from(expires)).query(Long.class).single();
        for (Order.Item item : items) {
            long product = found.get(item.sku()).id();
            jdbc.sql("INSERT INTO order_items (order_id, product_id, sku, name, quantity, price_cents) VALUES (?, ?, ?, ?, ?, ?)")
                .params(id, product, item.sku(), item.name(), item.quantity(), item.priceCents()).update();
            products.move(product, -item.quantity(), "order", id);
        }
        String response = json.writeValueAsString(new Order(id, request.customer(), Order.Status.PLACED, total, created, expires, items));
        jdbc.sql("UPDATE orders SET response = ? WHERE id = ?").params(response, id).update();
        return new Placed(id, response);
    }

    @Transactional(readOnly = true)
    public Order get(long id) {
        return read("WHERE id = :id", Map.of("id", id)).stream().findFirst()
            .orElseThrow(() -> new ShopException(HttpStatus.NOT_FOUND, "unknown-order", "no order " + id));
    }

    @Transactional(readOnly = true)
    public Order.Page list(String customer, Order.Status status, int limit, Long after) {
        Map<String, Object> params = new HashMap<>();
        String              where  = "WHERE true";
        if (customer != null) {
            where += " AND customer = :customer";
            params.put("customer", customer);
        }
        if (status != null) {
            where += " AND status = :status";
            params.put("status", status.name());
        }
        if (after != null) {
            where += " AND id < :after";
            params.put("after", after);
        }
        params.put("limit", limit + 1);
        List<Order> orders = read(where + " ORDER BY id DESC LIMIT :limit", params);
        boolean     more   = orders.size() > limit;
        return new Order.Page(more ? orders.subList(0, limit) : orders, more ? orders.get(limit - 1).id() : null);
    }

    @Transactional
    public Order change(long id, Order.Status target) {
        jdbc.sql("SELECT id FROM orders WHERE id = ? FOR UPDATE").param(id).query(Long.class).optional();
        Order order = get(id);
        if (order.status() == target)
            return order;
        boolean allowed = switch (target) {
            case PAID      -> order.status() == Order.Status.PLACED && Instant.now().isBefore(order.expiresAt());
            case SHIPPED   -> order.status() == Order.Status.PAID;
            case CANCELLED -> order.status() == Order.Status.PLACED || order.status() == Order.Status.PAID;
            default        -> false;
        };
        if (!allowed)
            throw new ShopException(HttpStatus.CONFLICT, "wrong-status", "the order is " + order.status());
        jdbc.sql("UPDATE orders SET status = ? WHERE id = ?").params(target.name(), id).update();
        if (target == Order.Status.CANCELLED)
            giveBack(id, "cancel");
        return get(id);
    }

    /** One transaction for each order, where an order locked by another instance or request is left for the next time. */
    @Scheduled(fixedDelay = 1000)
    public void expire() {
        boolean more = true;
        while (more)
            more = Boolean.TRUE.equals(transaction.execute((state) -> {
                Long id = jdbc.sql("SELECT id FROM orders WHERE status = 'PLACED' AND expires_at <= ? ORDER BY expires_at, id LIMIT 1 FOR UPDATE SKIP LOCKED")
                    .param(Timestamp.from(Instant.now())).query(Long.class).optional().orElse(null);
                if (id == null)
                    return false;
                jdbc.sql("UPDATE orders SET status = 'EXPIRED' WHERE id = ?").param(id).update();
                giveBack(id, "expiry");
                return true;
            }));
    }

    private void giveBack(long id, String reason) {
        record Back(long productId, int quantity) {
        }
        for (Back back : jdbc.sql("SELECT i.product_id, i.quantity FROM order_items i JOIN products p ON p.id = i.product_id"
                + " WHERE i.order_id = ? ORDER BY p.id FOR UPDATE OF p").param(id).query(Back.class).list())
            products.move(back.productId(), back.quantity(), reason, id);
    }

    private List<Order> read(String where, Map<String, ?> params) {
        List<Row> rows = jdbc.sql("SELECT id, customer, status, total_cents, created_at, expires_at FROM orders " + where).params(params).query(Row.class).list();
        Map<Long, List<Order.Item>> items = new HashMap<>();
        if (!rows.isEmpty())
            for (ItemRow item : jdbc.sql("SELECT order_id, sku, name, quantity, price_cents FROM order_items WHERE order_id IN (:ids) ORDER BY sku COLLATE \"C\"")
                    .param("ids", rows.stream().map(Row::id).toList()).query(ItemRow.class).list())
                items.computeIfAbsent(item.orderId(), (id) -> new ArrayList<>()).add(new Order.Item(item.sku(), item.name(), item.quantity(), item.priceCents()));
        return rows.stream().map((row) -> new Order(row.id(), row.customer(), Order.Status.valueOf(row.status()), row.totalCents(),
            row.createdAt().toInstant(), row.expiresAt().toInstant(), items.get(row.id()))).toList();
    }
}
