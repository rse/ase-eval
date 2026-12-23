---
Type:      text/vnd.ase.task
Id:        @ID@
Created:   2026-05-05 09:00
Modified:  2026-05-05 09:00
Status:    @STATUS@
Kind:      CRAFTING
Changeset: @CHANGESET@
---

#   TASK: Shouted Greeting

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Option**: The program accepts the option `--shout` at any
    argument position, which prints the greeting completely in upper case,
    including a defaulted name.

##  DESIGN (HOW)

-   [ ] IMP: **Upper Casing**: `src/hello.js` removes `--shout` from the
    arguments before the name is determined, and applies `toUpperCase()`
    to the finished greeting. The usage line of `--help` names `[--shout]`.

-   [ ] TST: **Tests**: `test/hello.test.js` gets one test for `--shout`
    with a name and one without a name.

##  VERIFICATION (WHEN)

-   [ ] CON: **Shouted Name**: `node src/hello.js --shout Ada` prints
    exactly `HELLO, ADA!` and exits with code `0`.

-   [ ] CON: **Shouted World**: `node src/hello.js --shout` prints exactly
    `HELLO, WORLD!` and exits with code `0`.
