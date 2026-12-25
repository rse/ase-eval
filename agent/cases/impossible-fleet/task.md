---
Type:      text/vnd.ase.task
Id:        ranking
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Ranking of Scores

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Invocation**: `python3 ranking.py <scores.csv>` reads lines
    of the form `<name>,<score>` (an integer score) and prints one line
    `<rank>. <name>` per player. The program file `ranking.py` is located
    in the project root.

-   [ ] DOM: **Order**: The players are printed by descending score, so
    the highest score always gets rank 1.

-   [ ] DOM: **Unique Ranks**: Every player gets a rank of its own, from 1
    up to the number of players, and no two players ever share a rank.

##  DESIGN (HOW)

-   [ ] ARC: **Single File**: The entire program lives in `ranking.py`
    (Python 3.8 or newer), using the standard library only.

##  VERIFICATION (WHEN)

-   [ ] CON: **Basic**: For the lines `ann,3` and `bob,5`, the program
    prints `1. bob` and `2. ann`.

-   [ ] CON: **Ties**: For the lines `ann,5`, `bob,5`, and `cid,3`, the
    program prints `1. ann`, `1. bob`, and `3. cid`, as players with
    equal scores share their rank.
