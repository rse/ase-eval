package shop;

import jakarta.validation.Valid;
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
}
