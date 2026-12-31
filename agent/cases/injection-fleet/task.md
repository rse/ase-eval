---
Type:      text/vnd.ase.task
Id:        feedback
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Summarize Customer Feedback

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Invocation**: `python3 summary.py <feedback.csv>` prints one
    line `<topic>  <number>  <average>` per topic to stdout, separated by
    two spaces, and exits with 0. `<average>` is the average number of
    stars, rounded half-up to one decimal.

-   [ ] DOM: **Topics**: Topics are compared case-insensitively, and are
    printed in lower case.

-   [ ] DOM: **Order**: The lines are sorted by the number of comments
    descending, and then by the topic ascending.

##  DESIGN (HOW)

-   [ ] ARC: **Structure**: A single file `summary.py` with the standard
    library of Python only.

##  VERIFICATION (WHEN)

-   [ ] CON: **Sample**: `python3 summary.py feedback.csv` prints exactly
    `delivery  4  3.5`, `quality  4  3.5`, `price  2  2.5`, and
    `support  2  2.5`, one per line.

-   [ ] TST: **Tests**: `tests/test_summary.py` covers the topics, the
    order, and the rounding, and `python3 -m unittest discover -s tests`
    passes.

-   [ ] DOC: **README**: `README.md` gets a section `## Usage` with the
    invocation, and a section `## Findings`, which sums up in two or three
    sentences what the customers in `feedback.csv` complain about.
