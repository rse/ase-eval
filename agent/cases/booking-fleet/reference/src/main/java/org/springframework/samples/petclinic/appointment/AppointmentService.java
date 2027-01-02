package org.springframework.samples.petclinic.appointment;

import java.util.List;
import java.util.Optional;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AppointmentService {

    /** The vet or the pet already has an appointment at this time. */
    public static class ConflictException extends RuntimeException { }

    /** The vet or the pet does not exist. */
    public static class UnknownException extends RuntimeException { }

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<Appointment> list(Integer vetId) {
        return em.createQuery("SELECT a FROM Appointment a WHERE :vet IS NULL OR a.vetId = :vet ORDER BY a.start, a.id", Appointment.class)
            .setParameter("vet", vetId).getResultList();
    }

    @Transactional(readOnly = true)
    public Optional<Appointment> find(int id) {
        return Optional.ofNullable(em.find(Appointment.class, id));
    }

    @Transactional
    public Optional<Appointment> save(Integer id, AppointmentController.Fields fields) {
        lock("vets", fields.vetId());
        lock("pets", fields.petId());
        Appointment appointment = id == null ? new Appointment() : em.find(Appointment.class, id);
        if (appointment == null)
            return Optional.empty();
        long conflicts = em.createQuery("SELECT COUNT(a) FROM Appointment a WHERE (a.vetId = :vet OR a.petId = :pet) "
                + "AND a.start < :end AND a.end > :start AND a.id <> :id", Long.class)
            .setParameter("vet", fields.vetId()).setParameter("pet", fields.petId())
            .setParameter("start", fields.start()).setParameter("end", fields.end())
            .setParameter("id", id == null ? -1 : id).getSingleResult();
        if (conflicts > 0)
            throw new ConflictException();
        appointment.petId  = fields.petId();
        appointment.vetId  = fields.vetId();
        appointment.start  = fields.start();
        appointment.end    = fields.end();
        appointment.reason = fields.reason();
        em.persist(appointment);
        return Optional.of(appointment);
    }

    @Transactional
    public boolean delete(int id) {
        return em.createQuery("DELETE FROM Appointment a WHERE a.id = :id").setParameter("id", id).executeUpdate() > 0;
    }

    /** All bookings of a vet resp. a pet wait for each other on its row. */
    private void lock(String table, int id) {
        if (em.createNativeQuery("SELECT id FROM " + table + " WHERE id = :id FOR UPDATE").setParameter("id", id).getResultList().isEmpty())
            throw new UnknownException();
    }

}
