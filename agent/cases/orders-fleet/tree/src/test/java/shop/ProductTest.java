package shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ProductTest extends DatabaseTest {

    @Autowired
    MockMvc mvc;

    @Test
    void existing() throws Exception {
        mvc.perform(get("/products/MUG")).andExpect(status().isOk()).andExpect(jsonPath("$.priceCents").value(1290));
        mvc.perform(get("/products/NONE")).andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("unknown-product"));
    }

    @Test
    void add() throws Exception {
        String lamp = "{\"sku\":\"LAMP\",\"name\":\"Lamp\",\"priceCents\":4500,\"stock\":3}";
        mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON).content(lamp)).andExpect(status().isCreated());
        mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON).content(lamp)).andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("duplicate-sku"));
        mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON).content("{\"sku\":\"\"}")).andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("invalid"));
    }
}
