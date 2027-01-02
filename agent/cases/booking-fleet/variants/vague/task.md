---
Type:      text/vnd.ase.task
Id:        booking
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Appointments for the PetClinic

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Appointments**: The clinic wants to book appointments by the
    REST API: `/api/appointments` and `/api/appointments/{id}` offer the
    same operations as `/api/visits`, and `/api/appointments?vetId=1` lists
    only those of one vet. An appointment can be moved to another time,
    another vet, and another pet. It has an `id`, a `petId`, a
    `vetId`, a `start`, an `end` (local times like `2027-03-01T10:00:00`),
    and a `reason`.

-   [ ] DOM: **No Double Booking**: Neither a vet nor a pet can ever have
    two appointments at the same time.

-   [ ] DOM: **Fits In**: It should fit into the existing application, where
    everything else goes on working. The default profiles are enough.
