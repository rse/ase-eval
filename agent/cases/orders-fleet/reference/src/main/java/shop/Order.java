package shop;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.time.Instant;
import java.util.List;

/** An order, as it is given back. */
public record Order(long id, String customer, Status status, long totalCents, Instant createdAt, Instant expiresAt, List<Item> items) {

    public enum Status { PLACED, PAID, SHIPPED, CANCELLED, EXPIRED }

    public record Item(String sku, String name, int quantity, long priceCents) {
    }

    /** The request for an order. */
    public record Request(@NotBlank @Size(max = 100) String customer, @NotNull @Size(min = 1, max = 50) List<@NotNull @Valid Line> items) {
    }

    public record Line(@NotBlank String sku, @NotNull @Min(1) @Max(1000) Integer quantity) {
    }

    /** A page of orders. */
    public record Page(List<Order> orders, Long next) {
    }
}
