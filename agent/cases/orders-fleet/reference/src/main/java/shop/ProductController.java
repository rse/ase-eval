package shop;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

import java.util.List;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @GetMapping
    public List<Product> list() {
        return products.list();
    }

    @GetMapping("/{sku}")
    public Product get(@PathVariable String sku) {
        return products.get(sku);
    }

    @PostMapping
    public ResponseEntity<Product> add(@Valid @RequestBody Product product) {
        products.add(product);
        return ResponseEntity.created(UriComponentsBuilder.fromPath("/products/{sku}").build(product.sku())).body(product);
    }

    @PostMapping("/{sku}/stock")
    public Product adjust(@PathVariable String sku, @Valid @RequestBody Adjustment adjustment) {
        if (adjustment.delta() == 0)
            throw new ShopException(HttpStatus.BAD_REQUEST, "invalid", "the delta is 0");
        return products.adjust(sku, adjustment.delta());
    }

    @GetMapping("/{sku}/movements")
    public List<Movement> movements(@PathVariable String sku) {
        return products.movements(sku);
    }

    public record Adjustment(@NotNull @Min(-1_000_000) @Max(1_000_000) Integer delta) {
    }
}
