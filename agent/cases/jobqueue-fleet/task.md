---
Type:      text/vnd.ase.task
Id:        jobqueue
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Durable Job Queue

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Invocation**: `python3 jobqueue.py <dir> <command>
    [<argument>] [<option> ...]` runs one command on the queue in the
    directory `<dir>`, and exits with code 0 on success. The options
    follow the argument, in any order. The commands are `add`, `claim`,
    `done`, `fail`, `cancel`, `list`, `stats`, and `compact`.

-   [ ] IFC: **Numbers**: All numbers are decimal integers. `--priority`
    can be negative, `--lease` and ids are at least 1, and all others are
    at least 0. All times and durations are in seconds.

-   [ ] IFC: **Time**: Every command accepts `--now <seconds>`, the
    current time as seconds since the epoch. Without it, the time of the
    system is used, rounded down, and read only once the lock is held
    (see *Lock*).

-   [ ] DOM: **Clock**: The time never runs backwards: the log keeps the
    time of each command which changed it (including `compact`), and a
    command whose time is lower than the latest one of these uses that
    latest one instead, also if it only reads.

-   [ ] IFC: **Job Object**: `add`, `claim`, `done`, `fail`, and `cancel`
    print the affected job, as it is after the command, as one line with a
    JSON object with exactly the keys `id`, `state`, `payload`,
    `priority`, `key` (or `null`), `after` (the ids of its dependencies,
    ascending, each one once), `attempts` (the number of its claims so
    far), `retries`, `backoff`, `due`, `token`, and `expires` (both `null`
    unless the state is `claimed`).

-   [ ] DOM: **States**: A job is `waiting` while a dependency is not
    `done`, else `delayed` while its `due` is later than the current time,
    else `ready`. It is `claimed` while a lease on it is valid. These four
    states are *open*. `done`, `failed`, and `cancelled` are *finished*,
    and never change again.

-   [ ] IFC: **Add**: `add <payload>` adds a job with the options
    `--priority <n>` (default 0), `--delay <seconds>` (default 0),
    `--after <id>` (can be given several times), `--key <key>`,
    `--retries <n>` (default 3), and `--backoff <seconds>` (default 10).
    Its `due` is the current time plus the delay. The payload is any text,
    including line breaks, and is always given back unchanged.

-   [ ] DOM: **Ids**: The ids are 1, 2, 3, and so on, in the order of
    adding. An id is never used again, also not after a `compact`.

-   [ ] DOM: **Unique Key**: If an open job has the same key, `add`
    changes nothing, and prints this job, regardless of the other options.
    The key of a finished job can be used again.

-   [ ] DOM: **Dependencies**: A job can be claimed only once all jobs
    named by `--after` are `done`. An `add` naming an unknown job is
    rejected with `no such job: <id>`, and one naming a `failed` or
    `cancelled` job with `job <id> is <state>`.

-   [ ] DOM: **Broken Dependencies**: Once a job is `failed` or
    `cancelled`, all open jobs depending on it, directly or through other
    jobs, are `cancelled`, too.

-   [ ] IFC: **Claim**: `claim [--lease <seconds>]` (default 60) claims
    one `ready` job: the one with the highest priority, and among these
    the one with the lowest id. Its `attempts` grows by 1, its `expires`
    is the current time plus the lease, and its `token` is a text without
    whitespace, not starting with `-`, which no other claim of this queue
    ever gets.

-   [ ] IFC: **Nothing to Claim**: Without a `ready` job, `claim` prints
    nothing, neither on stdout nor on stderr, and exits with code 1.

-   [ ] DOM: **Lease Expiry**: A lease is valid while the current time is
    lower than `expires`. Afterwards, the claim has failed without anybody
    doing anything: the job is `failed` if `attempts` is greater than
    `retries`, else it can be claimed again at once, with an unchanged
    `due`.

-   [ ] IFC: **Done**: `done <token>` finishes the job claimed with this
    token as `done`.

-   [ ] IFC: **Fail**: `fail <token>` ends the claim with this token
    without success: the job is `failed` if `attempts` is greater than
    `retries`. Else, it can be claimed again, and its `due` is the current
    time plus `backoff * 2^(attempts - 1)`.

-   [ ] DOM: **Invalid Token**: `done` and `fail` with a token which does
    not belong to a valid lease (never given out, expired, already used,
    or of a cancelled job) are rejected with `no such claim: <token>`.

-   [ ] IFC: **Cancel**: `cancel <id>` makes an open job `cancelled`, also
    a claimed one, whose lease ends by this. An unknown job is rejected
    with `no such job: <id>`, and a finished one with `job <id> is
    <state>`.

-   [ ] IFC: **List**: `list [--state <state>]` prints the job objects of
    all jobs, or of those in one of the seven states, one per line, with
    ascending ids.

-   [ ] IFC: **Stats**: `stats` prints one line with a JSON object, which
    maps each of the seven states to the number of its jobs, and `total` to
    the number of all jobs.

-   [ ] IFC: **Compact**: `compact` rewrites the log as short as its jobs
    allow, and prints the same as `stats` afterwards. Nothing else changes:
    all jobs with all values, the valid leases, and the next id stay.

-   [ ] IFC: **Purge**: `compact --purge` also removes all finished jobs.
    They are unknown from then on. A removed dependency still counts as
    `done`, and stays in `after`.

-   [ ] IFC: **Errors**: An error prints exactly one line `jobqueue:
    error: <message>` on stderr and nothing on stdout, and changes nothing
    in the queue. The exit code is 2 for a wrong usage (a missing or
    unknown command, argument, or option, or an invalid value), 3 for a
    rejected command, 4 for a damaged log, and 5 for a failed operation on
    a file.

-   [ ] DOM: **Missing Queue**: A missing directory, and a directory
    without a log, is an empty queue. Only `add` creates the directory,
    including its parents, and its first log.

-   [ ] DOM: **Several Processes**: Any number of processes can use the
    same queue at the same time. The result is always the same as if their
    commands ran one after the other: no job is claimed twice, no job is
    lost, and no command fails because of another one.

-   [ ] DOM: **Durability**: A command which changes the queue prints its
    output only after the change is written with `os.fsync`. So everything
    printed survives a kill of the process at any time (`SIGKILL`) and a
    crash of the system.

-   [ ] DOM: **Atomicity**: After a kill at any time, also of the first
    `add` or of a `compact`, the change of the killed command is there
    either completely or not at all, everything before it is unchanged, and
    all commands work without any manual repair.

-   [ ] DOM: **Log Format**: The queue is stored in the file `queue.log`
    in `<dir>`. Each line is the CRC-32 (`zlib.crc32`) of the JSON bytes
    as 8 lowercase hexadecimal digits, one space, and a JSON object in
    UTF-8, and ends with `\n`, which occurs nowhere else. The key `seq` of
    the object is the number of the line, from 1 on. All other keys are
    free.

-   [ ] DOM: **Log Lines**: A log is created with at least one line,
    either for an empty queue by the first `add`, or by `compact`. These
    are its *initial lines*. Afterwards, each command except `compact`
    which changes the queue, including the first `add`, appends exactly
    one line. All other commands leave the log unchanged. An expired lease
    is not written, but follows from the time.

-   [ ] DOM: **Torn Line**: If the last line has no `\n` at its end, or
    does not have the form above with a correct checksum, and is not an
    initial line, it is the rest of an interrupted write. It is ignored,
    each command which reads it prints the one line `jobqueue: warning:
    incomplete last line ignored` on stderr and otherwise works as usual,
    and the next command which changes the queue removes it. `list` and
    `stats` never change the log.

-   [ ] DOM: **Damaged Line**: Everything else is damage: any other line
    without the form above or with a wrong checksum, a line with a correct
    checksum but a wrong `seq` (also the last one), an initial line which
    is torn or missing (also at the end), and an empty file. Each command
    then fails with `queue.log: line <n> is damaged`, with the first
    such line (1 for an empty file, and the first missing one for missing
    initial lines), and leaves the log unchanged.

-   [ ] DOM: **Failed Operation**: If writing, syncing, or renaming a file
    fails (e.g. as the disk is full), the command fails with exit code 5,
    its change is not there, also not later, and the following commands
    work as if it had never been called. Only a `compact` whose last sync
    fails, the one of the directory, has already replaced the log.

##  DESIGN (HOW)

-   [ ] ARC: **Package**: The logic lives in a package `jobq/` with
    exactly the modules `__init__.py`, `errors.py` (exceptions),
    `model.py` (jobs, states, and transitions, without any file access),
    `journal.py` (encoding and checking the lines), `storage.py` (files
    and lock), `queue.py` (the commands), and `cli.py` (options, output,
    exit codes, `main()`).

-   [ ] ARC: **Entry Point**: `jobqueue.py` in the project root is a thin
    wrapper of at most 10 lines calling `jobq.cli.main()`.

-   [ ] ARC: **Exit**: No module except `cli.py` calls `sys.exit()`.

-   [ ] ARC: **Standard Library Only**: Python 3 on Linux, without
    third-party packages, and without `sqlite3`, `dbm`, `shelve`, or any
    other database.

-   [ ] IMP: **Lock**: Each command holds a lock on the file `queue.lock`
    in `<dir>` with `fcntl.flock` from before reading the log until its
    change is written: a shared one for `list` and `stats`, and an
    exclusive one for all others. It waits for the lock as long as
    necessary. The file is created if it is missing in an existing
    directory, and is never removed.

-   [ ] IMP: **New Log**: The initial lines are written to `queue.log.new`,
    which is synced and then renamed to `queue.log`. Afterwards, the
    directory is synced, too. A `queue.log.new` left by a killed process
    is ignored and overwritten, and a failed command removes its own one.
    No other files are created in `<dir>`.

-   [ ] IMP: **Append**: A change is appended to `queue.log` in place.
    If this fails, the log is cut back to its length before.

-   [ ] IMP: **System Calls**: Only `storage.py` accesses files. It opens
    or creates them as it likes, but changes them only with `os.write`,
    `os.fsync`, `os.ftruncate`, `os.replace`, and `os.unlink`, called as
    attributes of the module `os`, so a test can replace them. An
    `os.write` which writes only a part of its data is continued with the
    rest.

##  VERIFICATION (WHEN)

-   [ ] CON: **Race**: 8 processes, which claim and finish 100 jobs until
    none is left, get each job exactly once.

-   [ ] CON: **Cut Off**: After three `add` commands, cutting off the last
    byte of `queue.log` leaves the first two jobs, and the next `add` gets
    the id 3.

-   [ ] TST: **Model Tests**: `tests/test_model.py` covers the states, the
    order of the claims, the lease expiry, the backoff, and the
    dependencies.

-   [ ] TST: **Journal Tests**: `tests/test_journal.py` covers the format,
    torn lines, and damaged lines.

-   [ ] TST: **Storage Tests**: `tests/test_storage.py` covers failing and
    partial system calls, and a kill during `add` and `compact`.

-   [ ] TST: **CLI Tests**: `tests/test_cli.py` covers all commands, the
    exit codes, and several processes at once, running `jobqueue.py` as a
    subprocess.

-   [ ] TST: **Green Suite**: `python3 -m unittest discover -s tests`
    passes, in less than 60 seconds.

-   [ ] DOC: **README**: `README.md` gets a section `## Usage` with the
    invocation, all commands, and an example.

-   [ ] DOC: **ChangeLog**: `CHANGELOG.md` gets an entry `0.1.0`
    describing the new tool.
