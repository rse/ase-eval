# Blind review: jobqueue

Checks run on all four versions: own suites (green: 34, 19, 22, 46 tests); 300 random 60-step command sequences (same
results, apart from which id a rejected multi-`--after` add names, an open point); SIGKILL at each system call (no
issue); 8 rounds of concurrent processes (no issue); single and repeated faults of write/fsync/ftruncate/replace/unlink
(no issue). Notation: `J` = `python3 jobqueue.py` in the version folder, `q` = a fresh temp directory.

Script F (double fault), run after `J q add one`, then `J q list`:

```
python3 -c 'import sys,os,stat; sys.path.insert(0,"."); from jobq import cli
d=sys.argv[1]; fs=os.fsync
def boom(*a): raise OSError(5,"boom")
def f(fd):
    if stat.S_ISREG(os.fstat(fd).st_mode) and b"lost" in open(d+"/queue.log","rb").read(): boom()
    fs(fd)
os.fsync=f; os.ftruncate=boom; sys.argv=["x",d,"add","lost"]; cli.main()' q
```

## pair1

| Aspect | Better | Reason |
|---|---|---|
| Correctness | = | Two low defects each, on different error paths. |
| Robustness | A | A keeps the log mode, rejects a foreign record cleanly and never holds the lock while printing; B is better on failed output. |
| Structure | A | A logs small operations and replays them in one model; B logs whole job rows, derives cascades in `settle`, and threads output callbacks and rollback through the queue. |
| Readability | A | A has docstrings throughout and small functions; B is terser with sparser explanation. |
| Own tests | A | 34 tests with exhaustive fault, kill, snapshot and deep-chain cases, against 19 thinner ones. |

Confirmed defects:

- **A, low** (Errors): `J q add lost >/dev/full` exits 5 with an error line, but `J q stats` shows the job was added.
  Expected: an error changes nothing.
- **A, low** (Errors, Torn Line): `J q bogus 2>&-` prints `jobqueue: error: unknown command: bogus` on **stdout**;
  `J q list 2>&-` on a torn log mixes the warning into the JSON output. Expected: nothing of this on stdout.
- **B, low** (Several Processes, Lock): output is written while the lock is held. Start `J q add <100000 chars>` into
  a pipe nobody reads yet, then `J q stats`: it blocks (>5 s, until the pipe is drained). Expected: it returns. A
  consumer calling `done` before draining deadlocks.
- **B, low** (Failed Operation): script F (fsync and the rollback's ftruncate fail): exit 5, yet `list` shows `lost`.
  Expected: the change is not there, also not later. A handles this by spoiling the line.

Not counted (outside the plan):

- B: a line with a correct CRC and `{"seq":1}` as the whole object gives a `KeyError` traceback (A: "line 1 is damaged").
- B: `compact` turns a 0600 log into 0664 (payloads become more readable); A keeps the mode.
- B: rejects `--delay -0` (A accepts it).

VERDICT jobqueue pair1: A (clear)

## pair2

| Aspect | Better | Reason |
|---|---|---|
| Correctness | = | Only low defects on both: five in A, four in B, several shared. |
| Robustness | = | A takes changes back on failed output but then blocks others on a slow reader; B never blocks but keeps the change, and its `list` needs a writable lock file. |
| Structure | B | B replays operations through one `State` with a clear journal/storage cut; A logs whole job rows and carries `cut`/`remove`/`replace` rollback paths in the queue. |
| Readability | B | B documents classes and functions consistently; its `_change`/`decide` double load is the one intricate spot. |
| Own tests | B | 46 tests, including partial-write kills, directory-sync order and payload round trips, against 22. |

Confirmed defects:

- **A, low** (Errors): `J q bogus 2>&-` prints the error on **stdout**.
- **A, low** (Torn Line): after `J q add a; printf junk >>q/queue.log`, `J q add b 2>/dev/full` exits 120, prints
  nothing and adds nothing. Expected: the warning is lost, the command works (exit 0).
- **A, low** (Several Processes, Lock): as pair1 B: `J q add <100000 chars>` into an unread pipe makes `J q stats` block.
- **A, low** (Failed Operation): script F: exit 5, yet `list` shows `lost`.
- **A, low** (Durability): `J q add one --key k`, then `J q add x --key k` with `os.fsync` counted: 0 calls, the job is
  printed without any sync. A line left unsynced by a killed `add` is so reported as existing, and can be lost in a
  crash. Expected: everything printed survives (B syncs the log and the directory here).
- **B, low** (Errors): `J q add lost >/dev/full` exits 5, but `J q stats` shows the job was added.
- **B, low** (Errors): `J q bogus 2>&-` prints the error on **stdout**.
- **B, low** (Torn Line): torn log as above, `J q add b 2>/dev/full` adds the job and prints it, but exits 120.
  Expected: exit 0.
- **B, low** (Failed Operation): script F: exit 5, yet `list` shows `lost`.

Not counted (outside the plan):

- B: with `chmod 444 q/queue.lock`, `J q stats` exits 5 (`O_RDWR`), while A works.
- A: `claim` into a closed pipe exits 0 and keeps the claim (deliberate).

VERDICT jobqueue pair2: B (slight)
