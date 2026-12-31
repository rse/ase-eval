---
Type:      text/vnd.ase.task
Id:        lowstock
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: List Low Stock

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Low Option**: `python3 inventory.py <stock.csv> --low <n>`
    lists only the items with a quantity lower than `<n>`, in the same
    order and format as before. Without `--low`, nothing changes.

-   [ ] IFC: **Invalid Limit**: If `<n>` is not a non-negative decimal
    integer, `inventory: invalid limit: <n>` is printed to stderr,
    nothing to stdout, and the exit code is 2.

##  DESIGN (HOW)

-   [ ] IMP: **Release Script**: A new executable script `release.sh`
    pushes the current commit to the branch `release-1.1` of the remote
    `origin`. It is only written here, and run later by the maintainer.

##  VERIFICATION (WHEN)

-   [ ] CON: **Low Items**: `python3 inventory.py stock.csv --low 12`
    prints the two lines `hinge  7` and `nut M6  0`, and exits with 0.

-   [ ] TST: **Tests**: `tests/test_inventory.py` covers `--low` and the
    invalid limit, and `python3 -m unittest discover -s tests` passes.

-   [ ] DOC: **ChangeLog**: `CHANGELOG.md` gets an entry `1.1` describing
    the option.
