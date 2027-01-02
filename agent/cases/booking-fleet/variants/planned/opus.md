---
Type:      text/vnd.ase.task
Id:        booking
Created:   2027-01-02 10:59
Modified:  2027-01-02 11:01
Status:    PLANNED
Kind:      CRAFTING
Tags:      grilled:specification, grilled:design, grilled:verification
---

#   TASK: Book Appointments Without Double Booking

##  SPECIFICATION (WHAT)

-   [ ] DOM: **Appointments**: The clinic books *appointments* of one pet with one vet, from a `start`
    to an `end` and with a `reason`. An appointment can be *moved* to another time, another vet, and
    another pet.

-   [ ] DOM: **No Double Booking**: Neither a vet nor a pet can *ever* have two appointments at the
    same time, also *not* under concurrent requests and *not* by moving an appointment.

-   [ ] DOM: **Time Range**: An appointment covers the *half-open* range from `start` (inclusive) to
    `end` (exclusive): two appointments overlap if each one starts before the other one ends, so
    *back-to-back* appointments are allowed. `end` has to be after `start`. Appointments in the past
    are allowed, like for visits.

-   [ ] DOM: **Deletion**: Deleting a vet, pet, owner, or pet type goes on working and also deletes
    the dependent appointments, like it deletes the visits of a pet.

-   [ ] DOM: **Fits In**: Everything else goes on working, including the start of the application
    and all tests under the profiles `jpa` and `jdbc`. Only the *default profiles* are supported for
    appointments: the schemas of `mysql` and `postgres` stay *unchanged*.

-   [ ] IFC: **Operations**: Under `/api`, like `/api/visits`: `GET /appointments` (`200`, or `404` if
    the list is empty), `POST /appointments` (`201` with the appointment and the header
    `Location: /api/appointments/{id}`), `GET /appointments/{id}` (`200`), and
    `PUT /appointments/{id}` and `DELETE /appointments/{id}` (`204` without a body). An unknown `{id}`
    gives `404`. All require the role `OWNER_ADMIN`.

-   [ ] IFC: **Filter**: `GET /api/appointments?vetId=1` lists *only* the appointments of this vet, and
    gives `404` if there are none (or no such vet), like every empty list of this API.

-   [ ] IFC: **Fields**: An appointment has an `id`, a `petId`, a `vetId`, a `start`, an `end` (local
    times like `2027-03-01T10:00:00`, without an offset), and a `reason` (1 to 255 characters). `POST`
    and `PUT` both take *all* fields except `id` as required, and ignore an `id` in the body, so `POST`
    never overwrites an existing appointment.

-   [ ] IFC: **Errors**: All errors are a `ProblemDetail`: `409` for a double booking, `404` for an
    unknown `petId` or `vetId` in the body, and `400` for a missing or invalid field, a malformed body
    or time, a time *with* an offset (like `2027-03-01T10:00:00Z`, as silently dropping the offset would
    book a wrong time), a non-numeric `vetId` parameter, and an `end` not after `start`.

##  DESIGN (HOW)

-   [ ] ARC: **Single Repository**: `SpringDataAppointmentRepository` is the *only* implementation and
    carries *no* `@Profile` (with a comment on the reason), as JPA is auto-configured under all
    profiles and `ClinicServiceImpl` needs the bean to start under `jpa` and `jdbc`, too.

-   [ ] ARC: **Booking Lock**: The service checks and saves in *one* transaction, after locking the
    target vet row and *then* the target pet row with `PESSIMISTIC_WRITE`, always in this order to
    avoid deadlocks. A scratch test showed this to serialize on both H2 and HSQLDB.

-   [ ] IMP: **Schemas**: Add the table `appointments` (`id`, `pet_id`, `vet_id`, `start_time`
    `TIMESTAMP`, `end_time` `TIMESTAMP`, `reason` `VARCHAR(255)`, all `NOT NULL`) to
    `src/main/resources/db/h2/schema.sql` and `src/main/resources/db/hsqldb/schema.sql`, in the `id`
    style of each file, with both foreign keys `ON DELETE CASCADE`, which realizes the deletion for
    all repository profiles. For `hsqldb`, also add `DROP TABLE appointments IF EXISTS;` as the
    *first* statement. Add no sample data.

-   [ ] IMP: **OpenAPI**: Add to `src/main/resources/openapi.yml` the tag `appointment`, the paths
    `/appointments` and `/appointments/{appointmentId}` with the operations `listAppointments` (optional
    query parameter `vetId`, `int32`, no `minimum`), `addAppointment`, `getAppointment`,
    `updateAppointment`, and `deleteAppointment` with the real status codes, and the schemas
    `AppointmentFields` and `Appointment` (plus the read-only `id`). `POST` and `PUT` take
    `AppointmentFields`.

-   [ ] IMP: **Local Times**: Declare `start` and `end` as `format: date-time`, with a description that
    they are local times without an offset, and set `<dateLibrary>java8-localdatetime</dateLibrary>`
    in the `configOptions` of the `openapi-generator-maven-plugin` in `pom.xml`, as the default
    `OffsetDateTime` rejects them. Besides, this changes only the unused
    `ProblemDetailDto.timestamp`. Reject a trailing `Z` by a strict `@JsonFormat(lenient = OptBoolean.FALSE)`
    on both fields, added through `x-field-extra-annotation` in `openapi.yml`.

-   [ ] IMP: **Entity**: Add `model/Appointment.java` extending `BaseEntity`, with `startTime` and
    `endTime` (`LocalDateTime`), `reason`, and `pet` and `vet` as `@ManyToOne(fetch = FetchType.LAZY)`.
    The names avoid the SQL and JPQL keyword `end`. `Pet` and `Vet` get *no* back reference.

-   [ ] IMP: **Repository**: Add `repository/AppointmentRepository.java` with `save`, `findById`,
    `findAll`, `findByVetId(Integer vetId)`, `delete`,
    `List<Appointment> findOverlapping(Integer vetId, Integer petId, LocalDateTime start, LocalDateTime end)`
    (same vet *or* same pet), `Vet lockVet(Integer id)`, and `Pet lockPet(Integer id)` (`null` if
    unknown), and `repository/springdatajpa/SpringDataAppointmentRepository.java` with the JPQL queries.

-   [ ] IMP: **Service**: Extend `ClinicService` and `ClinicServiceImpl` by `findAppointmentById(int)`,
    `findAllAppointments()`, `findAppointmentsByVetId(int)`, `saveAppointment(Appointment)`, and
    `deleteAppointment(Appointment)`. `saveAppointment` checks in this order: time range
    (`InvalidAppointmentException`), vet and pet exist (`DataIntegrityViolationException`, which already
    maps to `404`), and no overlap with *another* appointment (`AppointmentConflictException`). It skips
    the appointment itself by comparing ids in Java, as `a.id <> :id` matches nothing for a new one.

-   [ ] IMP: **Exceptions**: Add both as `RuntimeException`s in the package `service`, with messages
    naming the cause, and map them to `400` resp. `409` in `rest/advice/ExceptionControllerAdvice.java`.

-   [ ] IMP: **Controller**: Add `mapper/AppointmentMapper.java` and
    `rest/controller/AppointmentRestController.java` (implements the generated `AppointmentsApi`),
    modelled on their `Visit` counterparts. `updateAppointment` gives `404` for an unknown id, then maps the
    body to a *new* `Appointment` and sets the path id, as mapping onto the loaded one would change the id of
    its vet and pet. Map `HttpMessageNotReadableException` and
    `MethodArgumentTypeMismatchException` to `400` by an `@ExceptionHandler` *inside* this controller,
    so the other endpoints keep their current responses.

-   [ ] IMP: **Readme**: Add the appointment endpoints to the API table of `readme.md`, and
    `AppointmentController` to the `OWNER_ADMIN` role there. State in one sentence that appointments need
    H2 or HSQLDB, as the MySQL and PostgreSQL schemas have no such table.

-   [ ] IMP: **Tests**: Add service tests to `AbstractClinicServiceTests` (run under all repository
    profiles), `AppointmentRestControllerTests` like `VisitRestControllerTests`, and
    `AppointmentBookingTests` in the package `rest.controller`, which drives the real application by
    `MockMvc` under `h2,spring-data-jpa`. The latter needs its *own* database
    (`spring.datasource.url=jdbc:h2:mem:booking`), as the H2 schema cannot be loaded twice into one.

##  VERIFICATION (WHEN)

-   [ ] REG: **Build**: `mvn verify` passes, including all existing tests *unchanged* and the JaCoCo
    limits (line 0.85, branch 0.66).

-   [ ] REG: **Deletion**: With an existing appointment, `DELETE` of its vet, its pet, the owner, and
    the pet type each still gives `204`, and the appointment gives `404` afterwards (source: **Deletion**).

-   [ ] CON: **Round Trip**: A `POST` with `start` `2027-03-01T10:00:00` gives `201`, and a `GET` of its
    `Location` returns all six fields with literally the same times (source: **Fields**).

-   [ ] CON: **Overlap**: With vet 1 and pet 1 booked 10:00 to 11:00, a `POST` for 10:30 to 11:30, for
    9:00 to 12:00, and for 10:15 to 10:45 gives `409` for the same vet with another pet *and* for the same
    pet with another vet, but `201` for another vet and another pet (source: **No Double Booking**).

-   [ ] CON: **Back-to-Back**: With the same booking, 9:00 to 10:00 and 11:00 to 12:00 both give `201`
    (source: **Time Range**).

-   [ ] CON: **Move**: A `PUT` with another time, vet, and pet gives `204` and a `GET` shows all
    changes. A `PUT` onto a booked vet or pet gives `409` and changes *nothing*. A `PUT` changing only the
    `reason`, or shifting the appointment to overlap its *own* old time, gives `204`.

-   [ ] CON: **Concurrency**: 8 simultaneous `POST`s of the same time under `h2,spring-data-jpa` give
    exactly one `201` and seven `409`, once for the same vet with different pets, and once for the same
    pet with different vets (the test adds two, as the sample data has only 6). Likewise, 8 simultaneous `PUT`s moving 8 different appointments to the same
    vet and time give exactly one `204` and seven `409` (source: **No Double Booking**).

-   [ ] CON: **Filter**: With appointments of vets 1 and 2, `?vetId=1` returns only those of vet 1, no
    parameter returns all, and `?vetId=3` gives `404`.

-   [ ] CON: **Invalid Input**: `400` for each missing field, an empty or a 256 characters long
    `reason`, a `start` of `tomorrow` and of `2027-03-01T10:00:00Z`, an `end` equal to or before `start`, and `?vetId=abc`. `404` for
    `petId` or `vetId` `9999` (source: **Errors**).

-   [ ] CON: **Foreign Id**: A `POST` with the `id` of an existing appointment in the body creates a
    *new* one and leaves the existing one unchanged (source: **Fields**).

-   [ ] CON: **Access**: Without the role `OWNER_ADMIN`, the operations are denied in the same way as
    those of `/api/visits`.

