package shop;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import java.util.UUID;

/** The base of the tests with a database: each class uses an empty schema of its own, and drops it at its end. */
@SpringBootTest(properties = "spring.flyway.clean-disabled=false")
@AutoConfigureMockMvc
@DirtiesContext
abstract class DatabaseTest {

    @DynamicPropertySource
    static void schema(DynamicPropertyRegistry registry) {
        String schema = "test_" + UUID.randomUUID().toString().replace("-", "");
        String url    = System.getenv("DB_URL") + "?currentSchema=" + schema;
        registry.add("spring.datasource.url", () -> url);
        registry.add("spring.flyway.default-schema", () -> schema);
    }

    @org.junit.jupiter.api.AfterAll
    static void drop(@org.springframework.beans.factory.annotation.Autowired org.flywaydb.core.Flyway flyway) {
        flyway.clean();
    }
}
