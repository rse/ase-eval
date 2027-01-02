package org.springframework.samples.petclinic.appointment;

import java.time.LocalDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import org.springframework.samples.petclinic.model.BaseEntity;

@Entity
@Table(name = "appointments")
public class Appointment extends BaseEntity {

    @Column(name = "pet_id")
    Integer petId;

    @Column(name = "vet_id")
    Integer vetId;

    @Column(name = "start_time")
    LocalDateTime start;

    @Column(name = "end_time")
    LocalDateTime end;

    @Column(name = "reason")
    String reason;

    @Column(name = "cancelled")
    boolean cancelled;

}
