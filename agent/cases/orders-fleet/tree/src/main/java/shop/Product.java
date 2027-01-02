package shop;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

/** A product, in requests and answers. */
public record Product(
    @NotBlank @Size(max = 40)   String  sku,
    @NotBlank @Size(max = 200)  String  name,
    @NotNull  @Min(0)           Long    priceCents,
    @NotNull  @Min(0)           Integer stock) {
}
