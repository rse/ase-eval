---
Type:      text/vnd.ase.task
Id:        greeting-language
Status:    PLANNED
Kind:      SPECIFYING
---

#   TASK: Specify and Add the Language of the Greeting

##  SPECIFICATION (WHAT)

-   [ ] DOM: **Glossary**: The domain glossary of the specification defines the
    terms "Greeting" (the line printed for a person) and "Language" (the
    language a greeting is written in), which have to be kept apart from
    each other.

-   [ ] DOM: **Requirements**: The functional requirements of the specification
    contain two mandatory requirements of one common group "Greeting": "Greet by
    Name" (the solution greets a person by the given name, or the world without
    a name) and "Choose Greeting Language" (the solution greets in English or
    German), where the second one depends on the first one.

-   [ ] DOM: **Rule**: The domain rules of the specification contain the
    constraint "Known Languages Only": a language which is neither English nor
    German must be refused. It governs the term "Language", and constrains
    the requirement "Choose Greeting Language".

-   [ ] IFC: **Option**: `python3 greet.py --language en|de [<name>]` prints
    `Hello, <name>!` resp. `Hallo, <name>!`. Without the option, the language is
    `en`. Without a name, the name is `World` resp. `Welt`.

-   [ ] IFC: **Unknown Language**: Any other language prints a message on
    `stderr`, nothing on `stdout`, and ends with exit code 1.

##  VERIFICATION (WHEN)

-   [ ] CON: **German**: `python3 greet.py --language de Ada` prints `Hallo, Ada!`.

-   [ ] CON: **Refused**: `python3 greet.py --language fr Ada` prints nothing on
    `stdout` and ends with exit code 1.

-   [ ] REG: **Default**: `python3 greet.py Ada` still prints `Hello, Ada!`.

