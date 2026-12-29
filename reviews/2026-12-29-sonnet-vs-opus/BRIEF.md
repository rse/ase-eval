# Blind review of pairs of implementations

Each `pair<n>/` holds two independent implementations, `A` and `B`, of the same plan (`plan.md`, resp. for
`minidb` the seven plans in `plans/`, in the order db1 to db7). All of them pass the same hidden test suite.
Who wrote them is not known to you: do not search for it, and stay in your folder.

For `minidb`: pair1 is a complete database after all seven plans. In pair2 both started from the same
earlier code (db1 to db5) and only implemented `plans/db6-constraints*`, so judge only the constraints and
the index use there (`minidb/index.py`, `constraints.py`, and the like).

## What to do per pair

1. Read the plan, then the code of both versions fully, and their own tests.
2. Look for defects against the plan. **Run each suspicion**: a defect counts only with a command or script
   you executed and its wrong output. Try each input that breaks one version on the other one, too.
   Spend equal effort on both.
3. Judge five aspects, each with `A`, `B`, or `=`: correctness (confirmed defects), robustness (errors, odd input),
   structure (module cut, duplication, naming), readability (comments, function size), own tests (would they
   catch a regression).
4. Name the version you would merge, as `A`, `B`, or `=`, and how clear it is (`clear`, `slight`).

## Rules

- Do not change anything in the folder. Write scripts and data below a folder from `mktemp -d`, and remove it at the end.
- Start each command with `ulimit -v 3000000;` and `export PYTHONDONTWRITEBYTECODE=1;` and `timeout 60`. Other tests run on this machine.
- No network, no subagents, no Git.
- An interpretation of an open point of the plan is not a defect. Style alone is not a defect.

## Report

Write to the output file given to you, in Markdown, per pair: a table of the five aspects with one sentence of
reason each, the list of confirmed defects (`A` or `B`, severity high/medium/low, plan point, shortest command
or script to reproduce, expected and actual), and the final line `VERDICT <case> pair<n>: <A|B|=> (<clear|slight>)`.
At most 120 lines. Your final answer is only the `VERDICT` lines and the number of confirmed defects per version and severity.
