# Shop

The products of a shop, as a REST service (Spring Boot 4.2, Java 21, PostgreSQL, Flyway).

    mvn verify              # builds target/shop-1.0.0.jar, and runs the tests
    mvn spring-boot:run     # runs the service

The database is given by `DB_URL`, `DB_USER`, and `DB_PASSWORD`, and the port by `SERVER_PORT` (default 8080). Flyway creates the tables
at the start. The tests use the same database, but each test class has a schema of its own (see `DatabaseTest`).

| Request                | Answer                                                                    |
|------------------------|---------------------------------------------------------------------------|
| `GET /products`        | all products by their SKU                                                 |
| `GET /products/{sku}`  | one product: `sku`, `name`, `priceCents`, `stock`                         |
| `POST /products`       | adds a product: 201, or 409 with the code `duplicate-sku`                 |

An error is a problem detail (RFC 9457, `application/problem+json`) with the additional member `code`.
