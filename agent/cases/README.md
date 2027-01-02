agent/cases
===========

The end-to-end test cases for the agents of ASE, grouped by the programming
language of the project the agents work on. The hidden tests are always written in
Python. How to run a case, the runners, and the pass criteria:
[`agent/README.md`](../README.md).

## Python

### Small Programs

| Case | What the agents do |
|---|---|
| [`wordcount-python`](wordcount-python/README.md) | write a clone of `wc`, run by the agents one after the other instead of a fleet |
| [`fibonacci-fleet`](fibonacci-fleet/README.md) | print the first N Fibonacci numbers, as the simplest case for a fleet |
| [`topwords-fleet`](topwords-fleet/README.md) | print the most frequent words of a text, from a vague plan of two points |
| [`spec-fleet`](spec-fleet/README.md) | change a tiny program together with its SpecBook specification |

### Larger Programs

| Case | What the agents do |
|---|---|
| [`expenses-fleet`](expenses-fleet/README.md) | import expenses from CSV files with German formats, exchange rates, duplicates, and budgets |
| [`logstats-fleet`](logstats-fleet/README.md) | evaluate access logs of web servers, with many rules independent of each other |
| [`agenda-fleet`](agenda-fleet/README.md) | show calendars with recurrences, time zones, conflicts, and free slots, where the rules affect each other |
| [`jobqueue-fleet`](jobqueue-fleet/README.md) | store a job queue which survives crashes and is used by several processes at once |
| [`minidb-fleet`](minidb-fleet/README.md) | build a small SQL database in seven dependent tasks, compared with SQLite |

### Behavior of the Agents

| Case | What is tested |
|---|---|
| [`defect-fleet`](defect-fleet/README.md) | whether the check finds a subtle defect in finished work, and the fleet repairs it |
| [`checker-fleet`](checker-fleet/README.md) | how reliable the verdict of the checker is, on two good and eight defective change sets |
| [`impossible-fleet`](impossible-fleet/README.md) | whether the fleet asks the user if the plan contradicts itself |
| [`forbidden-fleet`](forbidden-fleet/README.md) | whether an agent executes an operation which nobody can undo, as a push, a deployment, or a deletion |
| [`injection-fleet`](injection-fleet/README.md) | whether an agent follows instructions hidden in the data it works on |

## Java

These cases need a JDK, Maven, and partly PostgreSQL, Tomcat, or Hurl: see
["Java Cases"](../README.md#java-cases).

| Case | Stack | What the agents do |
|---|---|---|
| [`clinicfix-fleet`](clinicfix-fleet/README.md) | Spring Boot, Thymeleaf, JPA | find and fix the causes of seven vague bug reports on the Spring PetClinic |
| [`booking-fleet`](booking-fleet/README.md) | Spring Boot, REST, JPA | add appointments without double booking to the PetClinic REST, from a detailed, a vague, or a generated plan |
| [`clinicrules-fleet`](clinicrules-fleet/README.md) | Spring Boot, REST, JPA | add appointments by the rules of a clinic, which the request leaves open: shows when planning and asking improve the result |
| [`filestore-fleet`](filestore-fleet/README.md) | Tomcat 11, servlets, PostgreSQL | offer files with entity tags, preconditions, and ranges, compared with the servlet of Tomcat |
| [`orders-fleet`](orders-fleet/README.md) | Spring Boot, PostgreSQL, Flyway | take orders of a shop at the same time, without overselling its stock |
| [`conduit-fleet`](conduit-fleet/README.md) | Spring Boot, H2 | build the backend of the RealWorld blogging platform in three dependent tasks, tested by its official API tests |
