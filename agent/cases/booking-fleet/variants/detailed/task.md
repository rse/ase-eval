---
Type:      text/vnd.ase.task
Id:        booking
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Appointments for the PetClinic

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Resource**: `/api/appointments` and `/api/appointments/{id}`
    offer appointments. Each one is a JSON object with exactly the keys
    `id`, `petId`, `vetId`, `start`, `end`, and `reason`.

-   [ ] DOM: **Local Times**: `start` and `end` are local date-times without
    any time zone or offset, like `2027-03-01T10:00:00`, in requests and in
    responses.

-   [ ] IFC: **List**: `GET /api/appointments` returns all appointments with
    status 200, ordered by `start`, and `?vetId=<id>` only those of one vet.
    Without any result, the status is 404, like for the other lists.

-   [ ] IFC: **Get**: `GET /api/appointments/{id}` returns one appointment
    with status 200.

-   [ ] IFC: **Create**: `POST /api/appointments` takes all fields except
    `id`, and returns status 201, the created appointment, and the header
    `Location` with a path ending in `/api/appointments/{id}`.

-   [ ] IFC: **Change**: `PUT /api/appointments/{id}` takes the same fields
    and replaces all of them, including the pet and the vet. It returns
    status 204. An `id` in the body is ignored.

-   [ ] IFC: **Cancel**: `DELETE /api/appointments/{id}` removes the
    appointment for good, and returns status 204.

-   [ ] IFC: **Unknown Appointment**: Get, Change, and Cancel return status
    404 for an unknown id.

-   [ ] DOM: **Valid Fields**: All fields are required. `end` has to be later
    than `start`, and `reason` has 1 to 255 characters. Otherwise, Create
    and Change return status 400, and change nothing.

-   [ ] DOM: **Unknown Pet or Vet**: Create and Change return status 404 if
    the pet or the vet does not exist, and change nothing.

-   [ ] DOM: **No Double Booking**: Two appointments of the same vet, or of
    the same pet, never overlap. Two appointments overlap if each one starts
    before the other one ends, so one can start exactly when another one
    ends. Create and Change return status 409 for an overlap, and change
    nothing.

-   [ ] DOM: **Own Time**: Change compares with all appointments except the
    changed one itself, so it can be moved within its own time.

-   [ ] DOM: **Same Moment**: The rule holds also for requests at the same
    moment: exactly one of several overlapping ones succeeds, and each of the
    others returns status 409. This concerns Create and Change, and both the
    vet and the pet.

-   [ ] IFC: **Error Body**: The body of each response with status 409 is a
    problem detail like in the rest of the application, with at least
    `status`, `title`, and `detail`.

-   [ ] DOM: **Deleted Pets, Owners, and Vets**: Deleting a pet, an owner, a
    vet, or a pet type works as before, and removes the appointments of the
    removed pets resp. vet, too.

-   [ ] IFC: **Access**: With `petclinic.security.enable=true`, all operations
    need the role `OWNER_ADMIN`, like those of the visits.

-   [ ] IFC: **Existing API**: All other requests and responses stay unchanged.

-   [ ] IFC: **Documentation**: The paths appear in the OpenAPI description
    `/petclinic/v3/api-docs`, and in the table of `readme.md`.

##  DESIGN (HOW)

-   [ ] ARC: **Contract First**: The operations are defined in
    `src/main/resources/openapi.yml`, and the controller implements the
    interface generated from it, like the other ones.

-   [ ] ARC: **Layers**: The rules are in the service layer, in one
    transaction with the change. The controller only maps.

-   [ ] IMP: **Profiles**: Only the repository profile `spring-data-jpa` is
    needed, but the application still starts with `jpa` and `jdbc`. The table
    is added to the schemas of H2 and HSQLDB, which the tests use.

-   [ ] IMP: **Locking**: Requests at the same moment wait for each other by a
    lock in the database (e.g. on the rows of the vet and the pet), not by a
    lock in the memory of the application.

##  VERIFICATION (WHEN)

-   [ ] CON: **Overlap**: With an appointment of vet 1 and pet 1 from 10:00 to
    12:00, creating one from 11:45 to 13:00 for vet 1 and pet 2 returns 409,
    and one from 12:00 to 13:00 returns 201.

-   [ ] CON: **Race**: Of eight appointments for the same vet and time, sent at
    the same moment for eight pets, one returns 201 and seven return 409.

-   [ ] CON: **Move**: An appointment from 10:00 to 11:00 can be changed to
    10:30 to 11:30 with status 204.

-   [ ] CON: **Cascade**: After an appointment for a pet was created,
    `DELETE /api/pets/{id}` returns 204, and the appointment is gone.

-   [ ] REG: **Earlier Behavior**: All existing tests still pass unchanged.

-   [ ] TST: **Own Tests**: `mvn verify` passes, with tests for the points of
    the specification above, including the coverage check of the build.
