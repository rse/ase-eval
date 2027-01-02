package shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderTest extends DatabaseTest {

    @Autowired
    OrderService orders;

    @Autowired
    ProductService products;

    private static Order.Request request(int quantity) {
        return new Order.Request("Ann", List.of(new Order.Line("SHIRT", quantity)));
    }

    @Test
    void sameTime() {
        AtomicInteger placed = new AtomicInteger();
        IntStream.range(0, 20).parallel().forEach((i) -> {
            try {
                orders.place("same-" + i, request(1));
                placed.incrementAndGet();
            }
            catch (ShopException e) {
                assertEquals("out-of-stock", e.code());
            }
        });
        assertEquals(12, placed.get());
        assertEquals(0, products.get("SHIRT").stock());
        products.adjust("SHIRT", 12);
    }

    @Test
    void idempotency() {
        OrderService.Placed first = orders.place("key", request(1));
        assertEquals(first, orders.place("key", request(1)));
        assertEquals("key-reused", assertThrows(ShopException.class, () -> orders.place("key", request(2))).code());
        orders.change(first.id(), Order.Status.CANCELLED);
    }
}
