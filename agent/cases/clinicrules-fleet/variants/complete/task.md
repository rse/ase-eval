---
Type:      text/vnd.ase.task
Id:        clinicrules
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Appointments by the Rules of the Clinic

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Resource**: `/api/appointments` and `/api/appointments/{id}`
    offer appointments as JSON objects with `id`, `petId`, `vetId`, `start`,
    `end`, `reason`, and `cancelled`. `start` and `end` are local date-times
    without offset, like `2027-03-01T10:00:00`, in the time zone of the server.

-   [ ] IFC: **Operations**: `GET /api/appointments` lists all appointments
    which are not cancelled, and `?vetId=<id>` only those of one vet, with
    status 404 if there are none, like the other lists. `GET` with an id
    returns one (200), `POST` creates one (201, with the header `Location`),
    `PUT` changes all fields including the vet and the pet (204), and `DELETE`
    cancels one (204). An unknown id, pet, or vet gives status 404.

-   [ ] DOM: **Valid Fields**: All fields but `id` and `cancelled` are
    required, `end` is later than `start`, and `reason` has 1 to 255
    characters. Otherwise, the status is 400.

-   [ ] DOM: **Refusals**: Whatever is against one of the following rules is
    refused with status 409 and a problem detail (`status`, `title`, and
    `detail`), and changes nothing. All rules hold for `POST` and for `PUT`,
    where the changed appointment itself is never counted.

-   [ ] DOM: **No Double Booking**: Neither a vet nor a pet has two
    appointments at the same time.

-   [ ] DOM: **Break**: There are at least 10 minutes between two
    appointments of the same vet.

-   [ ] DOM: **Opening Hours**: An appointment is completely within the
    opening hours of one day: Monday to Friday from 08:00 to 18:00, Saturday
    from 09:00 to 12:00.

-   [ ] DOM: **Length**: An appointment takes exactly 20, 40, or 60 minutes.

-   [ ] DOM: **Time Frame**: `start` is in the future, and at most 90 days
    ahead.

-   [ ] DOM: **Limit per Owner**: An owner has at most 2 appointments ahead,
    for all pets together.

-   [ ] DOM: **Limit per Vet**: A vet has at most 6 appointments per day.

-   [ ] DOM: **Cancelling**: An appointment can be cancelled until 120 hours
    before its start. A cancelled one is kept: `GET` with its id still
    returns it with `"cancelled": true`. It blocks no time and counts for no
    limit, and `PUT` and `DELETE` return 404 for it.

-   [ ] DOM: **Same Moment**: All rules hold also for requests at the same
    moment, for the vet, the pet, and the limit per owner.

-   [ ] DOM: **Deletion**: Deleting pets, owners, vets, and pet types works as
    before, and removes their appointments, including the cancelled ones.

-   [ ] IFC: **Access**: With `petclinic.security.enable=true`, all operations
    need the role `OWNER_ADMIN`, like those of the visits.

-   [ ] IFC: **Documentation**: The paths appear in the OpenAPI description
    `/petclinic/v3/api-docs`. All existing requests stay unchanged.

##  DESIGN (HOW)

-   [ ] IMP: **Profiles**: The default profiles are enough, but the
    application still starts with `jpa` and `jdbc`, and with HSQLDB.

-   [ ] IMP: **Locking**: Requests at the same moment wait for each other by
    locks on the rows of the vet and the owner, always in the same order.

##  VERIFICATION (WHEN)

-   [ ] CON: **Race**: Of eight bookings at the same moment for the same vet
    and time, one returns 201 and seven return 409. Of eight bookings at the
    same moment for one owner, two return 201.

-   [ ] CON: **Free Again**: After a cancellation, the same vet can be booked
    for the same time again.

-   [ ] TST: **Own Tests**: `mvn verify` passes, with tests for the rules above.
