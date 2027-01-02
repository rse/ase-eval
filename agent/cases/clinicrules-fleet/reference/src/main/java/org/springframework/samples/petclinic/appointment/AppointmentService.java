package org.springframework.samples.petclinic.appointment;

import java.time.DayOfWeek;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AppointmentService {

    /** The appointment is against a rule of the clinic. */
    public static class ConflictException extends RuntimeException {
        ConflictException(String message) {
            super(message);
        }
    }

    /** The vet or the pet does not exist. */
    public static class UnknownException extends RuntimeException { }

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<Appointment> list(Integer vetId) {
        return em.createQuery("SELECT a FROM Appointment a WHERE a.cancelled = FALSE AND (:vet IS NULL OR a.vetId = :vet) ORDER BY a.start, a.id", Appointment.class)
            .setParameter("vet", vetId).getResultList();
    }

    @Transactional(readOnly = true)
    public Optional<Appointment> find(int id) {
        return Optional.ofNullable(em.find(Appointment.class, id));
    }

    @Transactional
    public Optional<Appointment> save(Integer id, AppointmentController.Fields fields) {
        LocalDateTime now = LocalDateTime.now(), start = fields.start(), end = fields.end();

        //  all bookings of an owner resp. a vet wait for each other on its row
        int owner = lock("owners WHERE id = (SELECT owner_id FROM pets WHERE id = :id)", fields.petId());
        lock("vets WHERE id = :id", fields.vetId());
        Appointment appointment = id == null ? new Appointment() : em.find(Appointment.class, id);
        if (appointment == null || appointment.cancelled)
            return Optional.empty();
        int own = id == null ? -1 : id;
        check(start.isAfter(now), "The appointment is in the past.");
        check(!start.toLocalDate().isAfter(now.toLocalDate().plusDays(90)), "The appointment is more than 90 days ahead.");
        boolean saturday = start.getDayOfWeek() == DayOfWeek.SATURDAY;
        check(start.getDayOfWeek() != DayOfWeek.SUNDAY && start.toLocalDate().equals(end.toLocalDate())
            && !start.toLocalTime().isBefore(LocalTime.of(saturday ? 9 : 8, 0))
            && !end.toLocalTime().isAfter(LocalTime.of(saturday ? 12 : 18, 0)), "The clinic is closed at this time.");
        check(Set.of(Duration.ofMinutes(20), Duration.ofMinutes(40), Duration.ofMinutes(60)).contains(Duration.between(start, end)),
            "An appointment takes 20, 40, or 60 minutes.");
        check(count("a.petId = :key AND a.start < :to AND a.end > :from", fields.petId(), start, end, own) == 0,
            "The pet already has an appointment at this time.");
        check(count("a.vetId = :key AND a.start < :to AND a.end > :from", fields.vetId(), start.minusMinutes(10), end.plusMinutes(10), own) == 0,
            "The vet already has an appointment at this time, or needs a break.");
        check(count("a.vetId = :key AND a.start < :to AND a.start >= :from", fields.vetId(), start.toLocalDate().atStartOfDay(),
            start.toLocalDate().plusDays(1).atStartOfDay(), own) < 6, "The vet has no more appointments on this day.");
        check(count("a.petId IN (SELECT p.id FROM Pet p WHERE p.owner.id = :key) AND a.start > :from AND a.start < :to", owner, now, now.plusYears(1), own) < 2,
            "The owner already has 2 appointments ahead.");
        appointment.petId  = fields.petId();
        appointment.vetId  = fields.vetId();
        appointment.start  = start;
        appointment.end    = end;
        appointment.reason = fields.reason();
        em.persist(appointment);
        return Optional.of(appointment);
    }

    @Transactional
    public boolean cancel(int id) {
        Appointment appointment = em.find(Appointment.class, id);
        if (appointment == null || appointment.cancelled)
            return false;
        check(!appointment.start.isBefore(LocalDateTime.now().plusHours(120)), "An appointment cannot be cancelled later than 5 days before.");
        appointment.cancelled = true;
        return true;
    }

    private void check(boolean valid, String message) {
        if (!valid)
            throw new ConflictException(message);
    }

    private long count(String condition, int key, LocalDateTime from, LocalDateTime to, int own) {
        return em.createQuery("SELECT COUNT(a) FROM Appointment a WHERE a.cancelled = FALSE AND a.id <> :own AND " + condition, Long.class)
            .setParameter("own", own).setParameter("key", key).setParameter("from", from).setParameter("to", to).getSingleResult();
    }

    private int lock(String row, int id) {
        List<?> found = em.createNativeQuery("SELECT id FROM " + row + " FOR UPDATE").setParameter("id", id).getResultList();
        if (found.isEmpty())
            throw new UnknownException();
        return ((Number) found.get(0)).intValue();
    }

}
