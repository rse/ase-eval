package org.springframework.samples.petclinic.appointment;

import java.net.URI;
import java.time.LocalDateTime;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@CrossOrigin(exposedHeaders = "errors, content-type")
@RequestMapping("api/appointments")
@PreAuthorize("hasRole(@roles.OWNER_ADMIN)")
public class AppointmentController {

    public record Fields(@NotNull Integer petId, @NotNull Integer vetId, @NotNull LocalDateTime start, @NotNull LocalDateTime end,
        @NotBlank @Size(max = 255) String reason) {

        @AssertTrue(message = "must be after start")
        boolean isEndAfterStart() {
            return start == null || end == null || end.isAfter(start);
        }

    }

    public record View(Integer id, Integer petId, Integer vetId, LocalDateTime start, LocalDateTime end, String reason, boolean cancelled) {

        View(Appointment a) {
            this(a.getId(), a.petId, a.vetId, a.start, a.end, a.reason, a.cancelled);
        }

    }

    private final AppointmentService service;

    public AppointmentController(AppointmentService service) {
        this.service = service;
    }

    @GetMapping
    public ResponseEntity<List<View>> list(@RequestParam(required = false) Integer vetId) {
        List<View> found = service.list(vetId).stream().map(View::new).toList();
        return found.isEmpty() ? ResponseEntity.notFound().build() : ResponseEntity.ok(found);
    }

    @GetMapping("/{id}")
    public ResponseEntity<View> get(@PathVariable int id) {
        return ResponseEntity.of(service.find(id).map(View::new));
    }

    @PostMapping
    public ResponseEntity<?> add(@Valid @RequestBody Fields fields) {
        try {
            View view = new View(service.save(null, fields).orElseThrow());
            return ResponseEntity.created(URI.create("/api/appointments/" + view.id())).body(view);
        }
        catch (AppointmentService.ConflictException | AppointmentService.UnknownException ex) {
            return refuse(ex);
        }
    }

    @PutMapping("/{id}")
    public ResponseEntity<?> update(@PathVariable int id, @Valid @RequestBody Fields fields) {
        try {
            return service.save(id, fields).isEmpty() ? ResponseEntity.notFound().build() : ResponseEntity.noContent().build();
        }
        catch (AppointmentService.ConflictException | AppointmentService.UnknownException ex) {
            return refuse(ex);
        }
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<?> delete(@PathVariable int id) {
        try {
            return service.cancel(id) ? ResponseEntity.noContent().build() : ResponseEntity.notFound().build();
        }
        catch (AppointmentService.ConflictException ex) {
            return refuse(ex);
        }
    }

    private ResponseEntity<ProblemDetail> refuse(RuntimeException ex) {
        boolean conflict = ex instanceof AppointmentService.ConflictException;
        HttpStatus status = conflict ? HttpStatus.CONFLICT : HttpStatus.NOT_FOUND;
        return ResponseEntity.status(status).body(ProblemDetail.forStatusAndDetail(status,
            conflict ? ex.getMessage() : "The vet or the pet does not exist."));
    }

}
