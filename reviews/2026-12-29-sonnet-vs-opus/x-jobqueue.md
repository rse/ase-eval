# Blind review: jobqueue

Method, the same for all four versions: read code and tests, ran the own suites (all green, 5-8 s), 450 random
command sequences compared between the versions (no difference in state, output, or exit code, except which bad
`--after` id is named first by pair2/A, an open point), every changing system call failed (once, always per name, all later ones)
and killed (before, in the middle, after), odd standard streams, crafted log lines, and 12 equivalent mutations
per version against its own tests. In the commands, `J` is `python3 jobqueue.py`, and `q` a queue with one ready job.
No version has a defect in the job model, the log format, or the kill safety.

## pair1

| Aspect      | Better | Reason |
|-------------|--------|--------|
| correctness | =      | A undoes a change whose output fails and B does not, but B undoes a failed append also if `ftruncate` fails, and A crashes on a well-formed line with unexpected keys. |
| robustness  | B      | B reports unusable records as damage, keeps the access mode of the log on `compact` (A: 600 becomes 664), and never holds the lock while printing; A is better with closed or full standard streams. |
| structure   | B      | B replays small operations through one `apply`, with a `Storage` class and lookups separate from transitions; in A output callbacks and undo are woven into the queue commands. |
| readability | B      | Both are short and clear; B has docstrings on nearly all functions and sections in the model, A often none. |
| own tests   | B      | 34 tests with failure and kill at each system call, 11 of 12 mutations caught; A has 19 and caught 8 (survived: missing `fsync` of the append, clock of a failed first `add`, digit limit, sync on reading). |

Confirmed defects:

-   **B, medium, Errors** ("changes nothing in the queue"): `J q claim >/dev/full; J q stats`. Expected: exit 5
    and the job still `ready`. Actual: exit 5, but `claimed` is 1, with a token nobody has seen. The same with a
    broken pipe. A: correct.
-   **B, low, Errors**: `J q claim >&-`. Expected: an error, as nothing can be printed. Actual: exit 0, no output, job claimed.
    A: exit 5, unchanged.
-   **B, low, Errors** ("nothing on stdout"): `J q done zz 2>&-`. Expected: empty stdout. Actual: the
    error line is on stdout (also the torn line warning, in front of the JSON of `list`). A: correct.
-   **A, medium, Several Processes / Lock** (held "until its change is written"): A prints while it holds the
    lock. `mkfifo f; sleep 6 <f & J q add "$(python3 -c 'print("x"*100000)')" >f & sleep 1; timeout 3 python3 jobqueue.py q stats`.
    Expected: the statistics at once. Actual: blocked until the reader ends (exit 124). B: 0.1 s.
-   **A, low, Errors / Damaged Line**: append line 2 with the body `{"seq":2}` and its correct CRC to a log with one line, then
    `J q list`. Expected: one line `jobqueue: error: ...`. Actual: traceback `KeyError: 'now'` and exit 1,
    which means "nothing to claim" for `claim`. B: `line 2 is damaged`, exit 4.
-   **A, low, Failed Operation** ("its change is not there, also not later"): patch `os.fsync` (for the grown log) and
    `os.ftruncate` to raise `EIO`, then `add("lost")`. Expected: error, and `list` shows only the old job.
    Actual: error, but `list` shows `lost`. B: correct, as it overwrites the first byte of the line.

Notes, no defects: A rejects `--delay -0`; A is about 3 to 4 times slower (1500 `add`: 9.6 s against 2.5 s, in process);
the README of A still says "Nothing is implemented yet".

VERDICT jobqueue pair1: B (slight)

## pair2

| Aspect      | Better | Reason |
|-------------|--------|--------|
| correctness | =      | A keeps a change whose output fails, B undoes it; but B blocks the queue while printing, and shows an unsynced job on a repeated keyed `add`. |
| robustness  | =      | A keeps working if stderr is full, but opens the lock file for writing, so a user with only read access to it cannot `list`; B can, but aborts an `add` if it cannot print the warning. |
| structure   | A      | A runs all changes through one `_change` and replays operations; B mixes output callbacks, undo, and creation of the log in `_commit`. |
| readability | A      | Both are clear; A names and documents nearly all methods and explains the sync decisions, though `_change` with its `decide` closures needs a second look. |
| own tests   | A      | 46 tests, 10 of 12 mutations caught, with a kill before, in, and after each call, and `compact` in parallel to the race; B has 22 and caught 9, but is the only one testing failing output of changes. |

Confirmed defects:

-   **A, medium, Errors** ("changes nothing in the queue"): `J q claim >/dev/full; J q stats`. Expected: exit 5
    and the job still `ready`. Actual: exit 5, but `claimed` is 1. The same with a broken pipe. B: correct for
    `/dev/full`; for a broken pipe it deliberately reports success (exit 0) and keeps the claim.
-   **B, medium, Several Processes / Lock** (held "until its change is written"): B prints while it holds the
    lock. `mkfifo f; sleep 6 <f & J q add "$(python3 -c 'print("x"*100000)')" >f & sleep 1; timeout 3 python3 jobqueue.py q stats`.
    Expected: the statistics at once. Actual: blocked until the reader ends (exit 124). A: 0.05 s.
-   **B, low, Durability** ("everything printed survives"): kill `add x --key k` at the `fsync` of its line, then
    `strace -y -e trace=fsync python3 jobqueue.py q add y --key k`. Expected: the log is synced before the job is printed.
    Actual: the job is printed with no sync of the log at all. A: syncs log and directory.
-   **A and B, low, Durability**: the same for `list` after such a kill: it prints the job without any sync of the log.
-   **A and B, low, Errors**: `J q claim >&-`. Expected: an error. Actual: exit 0, no output, job claimed.
-   **A and B, low, Errors** ("nothing on stdout"): `J q done zz 2>&-`. Expected: empty stdout. Actual: the
    error line is on stdout.
-   **A and B, low, Errors**: `J q done zz 2>/dev/full`. Expected: exit 3. Actual: exit 120. With a torn last line,
    `J q add b 2>/dev/full` also exits with 120; A has added the job then, B has not.
-   **A and B, low, Failed Operation** ("as if it had never been called"): with a torn last line, a single failing `os.write`
    in `add`. Expected: the next `list` still prints the warning. Actual: the torn line is gone and no
    warning follows, while the jobs are right.
-   **A and B, low, Failed Operation** ("also not later"): `os.fsync` of the grown log and `os.ftruncate` raise
    `EIO` in `add("lost")`. Expected: `list` without it. Actual: `list` shows `lost`.

Notes, no defects: A is about twice as fast for `add` (1500: 3.5 s against 7.9 s, in process); B accepts a
repeated `--delay` (last one wins), A rejects it; the README of B still says "Nothing is implemented yet".

VERDICT jobqueue pair2: A (slight)
