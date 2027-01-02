package filestore;

import jakarta.servlet.annotation.WebServlet;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

class HealthServletTest {

    @Test
    void path() {
        assertArrayEquals(new String[] { "/health" }, HealthServlet.class.getAnnotation(WebServlet.class).value());
    }
}
