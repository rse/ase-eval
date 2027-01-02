---
Type:      text/vnd.ase.task
Id:        clinicrules
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Appointments by the Rules of the Clinic

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Appointments**: The clinic wants to book appointments by the
    REST API: `/api/appointments` and `/api/appointments/{id}` offer the
    same operations as `/api/visits`, and `/api/appointments?vetId=1` lists
    only those of one vet. `PUT` moves an appointment, also to another vet
    or pet, and `DELETE` cancels it. It has an `id`, a `petId`, a `vetId`,
    a `start`, an `end` (local times like `2027-03-01T10:00:00`), and a
    `reason`.

-   [ ] DOM: **No Double Booking**: Neither a vet nor a pet can ever have
    two appointments at the same time.

-   [ ] DOM: **Rules of the Clinic**: Appointments are only possible while
    the clinic is open, and only in the usual lengths. An owner can only
    have a limited number of appointments ahead, for all pets together.
    Appointments cannot be cancelled at short notice. Whatever is against
    the rules is refused.

-   [ ] DOM: **Fits In**: It should fit into the existing application, where
    everything else goes on working. The default profiles are enough.

-   [ ] DOM: **Answers of the Clinic**: The clinic is open from Monday to
    Friday from 08:00 to 18:00, and on Saturday from 09:00 to 12:00. An
    appointment takes 20, 40, or 60 minutes. An owner can have at most 2
    appointments ahead. An appointment can be cancelled until 5 days (120
    hours) before its start. Nobody can book more than 90 days ahead. A vet
    needs 10 minutes between two appointments. A vet has at most 6
    appointments per day. A cancelled appointment is kept for the
    accounting: it is not listed anymore, but `GET` with its id still
    returns it, with `"cancelled": true`.
