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

-   [ ] DOM: **Appointment**: An appointment has `id`, `petId`, `vetId`, `start`, `end`, and `reason`.
    All are required, `reason` has 1..255 characters, `start` and `end` are local date-times without
    offset like `2027-03-01T10:00:00`, and `end` is *strictly after* `start`.
    Times in the past are accepted.

-   [ ] DOM: **No Double Booking**: Two appointments conflict if they share the `vetId` or the `petId`
    and `a.start < b.end` and `b.start < a.end`, so *back-to-back* ones are allowed. This holds for
    creating, moving, and *concurrent* requests; visits are not considered.

-   [ ] DOM: **Cascading Deletion**: Deleting a pet, vet, owner, or pet type still works and also
    deletes the affected appointments, as it does for visits.

-   [ ] DOM: **Supported Profiles**: Appointments work with `h2,spring-data-jpa` (default) and
    `hsqldb,spring-data-jpa` (test default). The `jdbc` and `jpa` profiles keep working; the MySQL
    and PostgreSQL schemas stay *unchanged*, so appointments are *unsupported* there.

-   [ ] IFC: **Endpoints**: Require `ROLE_OWNER_ADMIN` when security is enabled.
    `GET /api/appointments[?vetId=1]` returns 200, or 404 if the list is empty (as `/api/visits`);
    `POST` returns 201 with `Location: /api/appointments/{id}`; `GET /api/appointments/{id}` returns
    200; `PUT` (all fields, including `petId` and `vetId`) and `DELETE` return 204. An unknown `{id}`
    returns 404.

-   [ ] IFC: **Rejections**: An overlap returns 409; a missing or invalid field, a malformed
    or offset-carrying date-time, or `end` not after `start` returns 400; an unknown `petId` or `vetId` returns 404.
    A rejected request stores and changes *nothing*.

##  DESIGN (HOW)

-   [ ] ARC: **Plain Ids**: `Appointment` references pet and vet by `Integer` ids, not by
    associations. Foreign keys with `ON DELETE CASCADE` handle existence (the existing
    `DataIntegrityViolationException` handler yields 404) and cleanup, without touching any delete
    code.

-   [ ] ARC: **One Repository**: A single Spring Data `AppointmentRepository` *without* `@Profile`,
    so `ClinicServiceImpl` finds the bean in every profile. This deliberately deviates from the
    three-implementation pattern of the other repositories.

-   [ ] ARC: **Booking Lock**: Overlap check and save run in a `synchronized` method using a
    `TransactionTemplate`, so the commit happens *inside* the lock (`@Transactional` would commit
    after it). The guarantee covers *one application instance* only, and callers must not open an
    outer transaction.

-   [ ] IMP: **API Contract**: In `src/main/resources/openapi.yml` add tag `appointment`, paths
    `/appointments` (optional `int32` query `vetId`) and `/appointments/{appointmentId}`, and
    `operationId`s `listAppointments`, `addAppointment`, `getAppointment`, `updateAppointment`,
    `deleteAppointment`. Add schemas `AppointmentFields` (the `POST` and `PUT` body; `start` and
    `end` as `type: string`, `format: local-date-time`) and `Appointment` (plus `readOnly` `id`).

-   [ ] IMP: **Type Mapping**: In the `openapi-generator-maven-plugin` configuration of `pom.xml` add
    `typeMapping` `string+local-date-time=LocalDateTime` and `importMapping`
    `LocalDateTime=java.time.LocalDateTime`.

-   [ ] IMP: **Schemas**: Add table `appointments` (`id` identity, `pet_id`, `vet_id`, `start_time`
    and `end_time` as `TIMESTAMP`, `reason VARCHAR(255)`, all `NOT NULL`, both foreign keys
    `ON DELETE CASCADE`) to `src/main/resources/db/h2/schema.sql` and
    `src/main/resources/db/hsqldb/schema.sql`. In HSQLDB,
    `DROP TABLE appointments IF EXISTS;` goes *first*.

-   [ ] IMP: **Entity**: Add `model/Appointment.java` extending `BaseEntity`, table `appointments`,
    with `Integer petId`, `Integer vetId`, `LocalDateTime startTime`, `LocalDateTime endTime`, and
    `@NotEmpty String reason`.

-   [ ] IMP: **Repository**: Add `repository/AppointmentRepository.java` extending
    `Repository<Appointment, Integer>` with `findById(int)`, `findAll()`, `findByVetId(Integer)`,
    `save(Appointment)`, `delete(Appointment)`, and a `@Query` method
    `boolean existsOverlap(Integer petId, Integer vetId, LocalDateTime start, LocalDateTime end,
    Integer excludedId)`. New appointments exclude `-1`, as HSQLDB identities start at 0.

-   [ ] IMP: **Service**: In `ClinicService` and `ClinicServiceImpl` add `findAppointmentById(int)`
    (`null` if missing), `findAllAppointments()`, `findAppointmentsByVetId(int)`,
    `deleteAppointment(Appointment)`, and `boolean saveAppointment(Appointment)`, which returns
    `false` and saves nothing on a conflict.

-   [ ] IMP: **Mapper**: Add `mapper/AppointmentMapper.java` with
    `toAppointment(AppointmentFieldsDto)`, `toAppointmentDto(Appointment)`, and
    `toAppointmentsDto(Collection<Appointment>)`, mapping `start`/`end` to `startTime`/`endTime`.

-   [ ] IMP: **Controller**: Add `rest/controller/AppointmentRestController.java` implementing
    `AppointmentsApi` in the style of `VisitRestController`. A local
    `@ExceptionHandler(HttpMessageNotReadableException.class)` returns 400, as
    `ExceptionControllerAdvice` (unchanged) would return 500.

##  VERIFICATION (WHEN)

-   [ ] REG: **Existing Tests**: `mvn test` passes, including the unchanged `jdbc` and `jpa` profile
    service tests.

-   [ ] CON: **Lifecycle**: In a new `rest/controller/AppointmentRestControllerTests.java` with the
    *real* service and database: `POST` returns 201, `GET` returns the same values (date-times with
    seconds), `PUT` moves time, vet, and pet, `?vetId=1` lists only vet 1, and after `DELETE` the
    `GET` returns 404.

-   [ ] CON: **Overlaps**: With vet 1 and pet 1 booked 10:00-11:00: same vet 10:30-11:30, same pet
    10:59-11:30, and enclosing 09:00-12:00 return 409; 09:00-10:00 and 11:00-12:00 return 201;
    shifting the booking itself to 10:15-10:45 returns 204; moving another one onto it returns 409
    and leaves it unchanged.

-   [ ] CON: **Concurrency**: 10 parallel `POST`s for the same free slot yield exactly *one* 201 and
    nine 409.

-   [ ] CON: **Bad Input**: `end` equal to or before `start`, a missing `reason`, and
    `"start": "tomorrow"`,
    `2027-03-01T10:00:00Z`, and `2027-03-01T10:00:00+01:00` return 400; `petId` or `vetId` 999 returns 404 on `POST` and `PUT`.

-   [ ] CON: **Deletion**: Deleting a pet, vet, owner, or pet type that has an appointment returns
    204, and that appointment then returns 404.

-   [ ] CON: **Default Run**: Against `mvn spring-boot:run` (H2), a `POST` to
    `http://localhost:9966/petclinic/api/appointments` returns 201 and repeating it returns 409.

