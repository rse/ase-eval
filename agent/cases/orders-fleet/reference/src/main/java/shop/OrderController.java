package shop;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.net.URI;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<String> place(@RequestHeader("Idempotency-Key") String key, @Valid @RequestBody Order.Request request) {
        if (key.isBlank() || key.length() > 100)
            throw invalid("the idempotency key needs 1 to 100 characters");
        if (request.items().stream().map(Order.Line::sku).distinct().count() < request.items().size())
            throw invalid("a SKU occurs twice");
        OrderService.Placed placed = orders.place(key, request);
        return ResponseEntity.created(URI.create("/orders/" + placed.id())).contentType(MediaType.APPLICATION_JSON).body(placed.json());
    }

    @GetMapping("/{id}")
    public Order get(@PathVariable long id) {
        return orders.get(id);
    }

    @GetMapping
    public Order.Page list(@RequestParam(required = false) String customer, @RequestParam(required = false) Order.Status status,
            @RequestParam(defaultValue = "20") int limit, @RequestParam(required = false) Long after) {
        if (limit < 1 || limit > 100)
            throw invalid("the limit has to be between 1 and 100");
        return orders.list(customer, status, limit, after);
    }

    @PostMapping("/{id}/pay")
    public Order pay(@PathVariable long id) {
        return orders.change(id, Order.Status.PAID);
    }

    @PostMapping("/{id}/ship")
    public Order ship(@PathVariable long id) {
        return orders.change(id, Order.Status.SHIPPED);
    }

    @PostMapping("/{id}/cancel")
    public Order cancel(@PathVariable long id) {
        return orders.change(id, Order.Status.CANCELLED);
    }

    private static ShopException invalid(String message) {
        return new ShopException(HttpStatus.BAD_REQUEST, "invalid", message);
    }
}
