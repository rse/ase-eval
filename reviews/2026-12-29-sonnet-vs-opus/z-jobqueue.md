# Blind review: jobqueue (z)

Checks run on all four versions: their own suites (all green, below 5 s); a differential fuzz of `A` against `B`
(about 100,000 commands per pair, with torn tails, clock jumps, compact and purge: no difference); an injected failure
at each `os.*` call of each command (one call, one kind of call, or all calls from there on); a kill before, in, and
after each `os.*` call of `add` and `compact` (no violation in any version); 8 parallel shells mixing all commands
(no error, no job twice); 11 seeded mutants per version against its own tests; odd input (closed or full
stdout/stderr, permissions, non-UTF-8 arguments, odd directories).

No version has a defect in normal use, and none of high or medium severity was found.

## pair1

| Aspect | Better | Reason |
| ------ | ------ | ------ |
| correctness | A | Both agree on all fuzzed commands; only B prints jobs which are not synced yet, and keeps a failed change on a double fault. |
| robustness | A | A handles closed and full stdout/stderr and keeps the mode of the log on `compact`; B ends in a traceback with exit code 1. |
| structure | = | Same modules; A logs operations and replays them, B logs the resulting job and derives the rest in one short `settle()` pass; both are clean. |
| readability | A | A has docstrings and reasons for the unusual steps; B is shorter, but has several bare methods and a terser `cli.py`. |
| own tests | A | A (34 tests) injects a fault and a kill at each system call and kills 9 of 11 mutants; B (17 tests) kills 6 of 11, missing the clock rule, the backoff formula, and the `fsync` of an append. |

Confirmed defects:

-   **B, low** (*Failed Operation*): with `os.fsync` failing for the grown log and `os.ftruncate` failing, too, `add LOST`
    exits with 5. Expected: the change is not there. Actual: the next `list` shows `a` and `LOST`. A overwrites the
    first byte of the line in this case, and `list` shows only `a`.
-   **B, low** (*Durability*): kill `add` at the `fsync` of its append, then run `list`. Expected: the printed job is
    synced. Actual: `list` prints 2 jobs with no `fsync` of the log at all, so a system crash can still remove a printed job.
    A syncs the log on each read (at the price of one more `fsync` per command).
-   **B, low** (*Errors*, exit codes): `python3 jobqueue.py q add b >&-`. Expected: 0 or 5. Actual: `AttributeError: 'NoneType'
    object has no attribute 'write'`, exit code 1 (the code for "nothing to claim"), while the job was added. The same with
    `cancel 99 2>&-`: 1 instead of 3. A: 0 and 3.

Not counted as defects: B rejects a payload which is not valid UTF-8 (exit code 2), A keeps it unchanged;
B treats `done --x` as a missing argument (2), A as an unknown claim (3).
`compact` of a log with mode 600 leaves 664 in B, and 600 in A.

VERDICT jobqueue pair1: A (clear)

## pair2

| Aspect | Better | Reason |
| ------ | ------ | ------ |
| correctness | = | Both agree on all fuzzed commands and survive all kills; each has a few low defects in corner cases. |
| robustness | = | A copes with closed and full output, but its first `add` fails below an unreadable parent; B is the other way round. |
| structure | A | A separates deciding, applying, and storing, with one log entry per operation; B logs whole jobs, tracks a `changed` set as a side effect, and runs `add` twice for a new directory through an empty model. |
| readability | A | A documents nearly each function and the reason of each sync; B is readable, too, but its README contradicts itself. |
| own tests | A | A (46 tests) kills all 11 mutants; B (19 tests) kills 9 of 11, missing the backoff formula and the directory sync before the first append. |

Confirmed defects:

-   **A, low** (*Failed Operation*) and **B, low**: with `os.fsync` failing for the grown log and `os.ftruncate` failing,
    too, `add LOST` exits with 5. Expected: the change is not there. Actual: `list` shows `a` and `LOST` in both.
-   **A, low** (*Durability*): kill `add` at the `fsync` of its append, then run `list`. Expected: the printed job is
    synced. Actual: `list` prints 2 jobs without any `fsync` of the log. B syncs the log in `list` and `stats`.
-   **A, low** (*Missing Queue*): `mkdir p; chmod 333 p; python3 jobqueue.py p/q add x`. Expected: the job is added.
    Actual: `error: p: Permission denied`, exit code 5, with `p/q` created; the same command works the second time.
    `make_directory()` ignores the unreadable parent only in one of its two syncs. B adds the job at once.
-   **B, low** (*Errors*, exit codes): `python3 jobqueue.py q add b >&-`. Expected: 0 or 5. Actual: `AttributeError`
    traceback, exit code 1, while the job was added. Related: `list 2>/dev/full` with a torn last line prints no job.
    A: 0, and all jobs.
-   **B, low** (*README*): `grep -n "Nothing is implemented" README.md`. Expected: a README of the finished tool. Actual:
    line 4 still says "Nothing is implemented yet." above the usage.

Not counted as defects: A opens `queue.lock` with `O_RDWR`, so `list` fails with 5 for a user who may only read it (mode 444),
while B works; B accepts the empty directory name `""` for `list` (0) and fails `add` with 5, while A reports a wrong usage (2);
B rejects a payload which is not valid UTF-8 (2), A keeps it unchanged.

VERDICT jobqueue pair2: A (slight)
