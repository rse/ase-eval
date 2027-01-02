package conduit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {

    @Autowired
    MockMvc mvc;

    @Test
    void register() throws Exception {
        String ann = "{\"user\":{\"username\":\"ann\",\"email\":\"ann@x.org\",\"password\":\"password\"}}";
        mvc.perform(post("/api/users").contentType(MediaType.APPLICATION_JSON).content(ann)).andExpect(status().isCreated());
        mvc.perform(post("/api/users").contentType(MediaType.APPLICATION_JSON).content(ann)).andExpect(status().isConflict());
        mvc.perform(post("/api/users/login").contentType(MediaType.APPLICATION_JSON).content(ann)).andExpect(status().isOk());
        mvc.perform(get("/api/user").header("Authorization", "Token x")).andExpect(status().isUnauthorized());
    }

    @Test
    void slugs() {
        assertEquals("a-b-ü1", ArticleRepository.slugOf("  A, b: Ü1!"));
        assertEquals("", ArticleRepository.slugOf("!?"));
    }
}
