package org.springframework.samples.petclinic.appointment;

import java.time.DayOfWeek;
import java.time.LocalDate;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@WithMockUser(roles = "OWNER_ADMIN")
class AppointmentControllerTests {

    @Autowired
    private WebApplicationContext context;

    @Test
    void bookChangeAndCancel() throws Exception {
        MockMvc mvc = MockMvcBuilders.webAppContextSetup(context).build();
        LocalDate day = LocalDate.now().plusDays(14).with(DayOfWeek.MONDAY);
        String body = ("{\"petId\":1,\"vetId\":1,\"start\":\"2031-01-06T10:00:00\",\"end\":\"2031-01-06T10:40:00\",\"reason\":\"check\"}").replace("2031-01-06", day.toString());
        mvc.perform(get("/api/appointments")).andExpect(status().isNotFound());
        String location = mvc.perform(post("/api/appointments").contentType(MediaType.APPLICATION_JSON).content(body))
            .andExpect(status().isCreated()).andReturn().getResponse().getHeader("Location");
        mvc.perform(post("/api/appointments").contentType(MediaType.APPLICATION_JSON).content(body)).andExpect(status().isConflict());
        mvc.perform(post("/api/appointments").contentType(MediaType.APPLICATION_JSON).content(body.replace("\"vetId\":1", "\"vetId\":999")))
            .andExpect(status().isNotFound());
        mvc.perform(post("/api/appointments").contentType(MediaType.APPLICATION_JSON).content(body.replace("T10:40", "T10:00")))
            .andExpect(status().isBadRequest());
        mvc.perform(put(location).contentType(MediaType.APPLICATION_JSON).content(body)).andExpect(status().isNoContent());
        mvc.perform(get(location)).andExpect(status().isOk());
        mvc.perform(get("/api/appointments?vetId=1")).andExpect(status().isOk());
        mvc.perform(delete(location)).andExpect(status().isNoContent());
        mvc.perform(get(location)).andExpect(status().isOk()).andExpect(jsonPath("$.cancelled").value(true));
        mvc.perform(delete(location)).andExpect(status().isNotFound());
    }

}
