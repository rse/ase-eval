package shop;

import java.time.Instant;

/** A change of the stock of a product. */
public record Movement(int delta, String reason, Long orderId, Instant createdAt) {
}
