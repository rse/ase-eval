#!/usr/bin/env python3
"""Check a finished "jobqueue.py" for crash defects beyond the hidden suite: the system calls of
"storage.py" are replaced (see "System Calls" in the plan), so that a command is killed or fails at each
single one of them, and several processes are killed at random over a longer time.

Usage: crash.py <project> [<check> ...]"""

import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

#   runs "jobqueue.py" with the fault <mode>:<call>:<number>, and writes each call on the queue to a trace
WRAPPER = '''
import errno, os, runpy, signal, sys
project, root, trace, mode, call, number = sys.argv[1:7]
sys.argv = [ os.path.join(project, "jobqueue.py"), *sys.argv[7:] ]
sys.path[0] = project
log   = os.open(trace, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
real  = { name: getattr(os, name) for name in ("write", "fsync", "ftruncate", "replace", "unlink", "rename", "remove", "fdatasync") }
count = 0
def name_of(arg, dir_fd=None):
    if hasattr(arg, "fileno"):
        arg = arg.fileno()
    if dir_fd is not None:
        arg = os.path.join(os.readlink(f"/proc/self/fd/{dir_fd}"), arg)
    try:
        path = os.readlink(f"/proc/self/fd/{arg}") if isinstance(arg, int) else os.path.abspath(os.fspath(arg))
    except OSError:
        return None
    if path == root:
        return "."
    return os.path.basename(path) if os.path.dirname(path) == root else None
def patch(name):
    def replaced(arg, *args, **opts):
        global count
        file = name_of(arg, opts.get("src_dir_fd", opts.get("dir_fd"))) if arg != 1 else "stdout"
        if file is None:
            return real[name](arg, *args, **opts)
        real["write"](log, f"{name} {file}\\n".encode())
        if file == "stdout":
            return real[name](arg, *args, **opts)
        if mode == "short" and name == "write":
            return real[name](arg, bytes(args[0])[:7])
        hit = False
        if call in ("any", name):
            count += 1
            hit = count == int(number)
        if hit:
            real["write"](log, b"HIT\\n")
            if mode in ("half", "error") and name == "write":
                data = bytes(args[0])
                real[name](arg, data[:len(data) // 2])
            if mode == "after":
                real[name](arg, *args, **opts)
            if mode == "error":
                raise OSError(errno.ENOSPC, "No space left on device")
            os.kill(os.getpid(), signal.SIGKILL)
        return real[name](arg, *args, **opts)
    return replaced
for name in real:
    setattr(os, name, patch(name))
class Out:
    def __init__(self, base): self.base = base
    def __getattr__(self, name): return getattr(self.base, name)
    def write(self, text):
        real["write"](log, b"write stdout\\n")
        return self.base.write(text)
sys.stdout = Out(sys.stdout)
runpy.run_path(sys.argv[0], run_name="__main__")
'''

WARNING = "jobqueue: warning: incomplete last line ignored\n"
PROJECT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else sys.exit(__doc__)
PROGRAM = os.path.join(PROJECT, "jobqueue.py")
TMP     = os.path.realpath(tempfile.mkdtemp(prefix="jobqueue-crash-"))
CHECKS: list[Callable[[], None]] = []
ENV     = { **os.environ, "PYTHONDONTWRITEBYTECODE": "1" }


def check(function: Callable[[], None]) -> Callable[[], None]:
    CHECKS.append(function)
    return function


def expect(condition: object, *details: object) -> None:
    if not condition:
        raise AssertionError(" ".join(str(detail) for detail in details))


class Queue:
    """A queue in its own directory."""

    serial = 0
    lock   = threading.Lock()

    def __init__(self, source: "Queue | None" = None) -> None:
        with Queue.lock:
            Queue.serial += 1
            self.dir = os.path.join(TMP, f"q{Queue.serial}")
        self.log   = os.path.join(self.dir, "queue.log")
        self.trace = self.dir + ".trace"
        if source is not None and os.path.isdir(source.dir):
            shutil.copytree(source.dir, self.dir)

    def run(self, *args: object, fault: str = "", now: int = 1000) -> tuple[int, str, str]:
        """Run a command, optionally with a fault."""
        command = [ PROGRAM ] if fault == "" else [ os.path.join(TMP, "wrapper.py"), PROJECT, self.dir, self.trace, *fault.split(":") ]
        result  = subprocess.run([ sys.executable, *command, self.dir, *map(str, args), "--now", str(now) ],
                                 capture_output=True, text=True, encoding="utf-8", timeout=60, env=ENV)
        return result.returncode, result.stdout, result.stderr

    def ok(self, *args: object, now: int = 1000) -> list[dict]:
        """Run a command which has to work, also after a crash."""
        code, out, err = self.run(*args, now=now)
        expect(code == 0 and err in ("", WARNING), args, "failed:", code, err)
        return [ json.loads(line) for line in out.split("\n")[:-1] ]

    def calls(self) -> list[str]:
        """Provide the calls of the last run with a fault."""
        if not os.path.exists(self.trace):
            return []
        with open(self.trace, encoding="utf-8") as file:
            result = file.read().splitlines()
        os.unlink(self.trace)
        return result

    def read(self) -> bytes:
        with open(self.log, "rb") as file:
            return file.read()

    def write(self, data: bytes) -> None:
        with open(self.log, "wb") as file:
            file.write(data)


def sample() -> Queue:
    """Provide a queue with jobs in several states, where the token of job 1 is valid."""
    queue = Queue()
    queue.ok("add", "a" * 50, "--key", "k", "--priority", 5)
    queue.ok("add", "b")
    queue.ok("add", "c", "--after", 1)
    queue.ok("add", "d", "--delay", 100)
    queue.ok("cancel", 4)
    queue.ok("claim")
    return queue


def token(queue: Queue) -> str:
    return queue.ok("list", "--state", "claimed")[0]["token"]


def sweep(base: Queue, args: list, faults: list[str], verify: Callable) -> int:
    """Run a command on copies of a queue, with a fault at the first call, the second one, and so on."""
    expected = Queue(base)
    code, _, err = expected.run(*args)
    expect(code == 0, args, "failed:", err)
    before, after = base.ok("list"), expected.ok("list")

    def one(fault: str) -> int:
        for number in range(1, 200):
            queue  = Queue(base)
            result = queue.run(*args, fault=f"{fault}:{number}")
            if "HIT" not in queue.calls():
                return number - 1
            try:
                verify(queue, result, before, after)
            except AssertionError as error:
                raise AssertionError(f"{args[0]} with {fault}:{number}: {error}") from None
        raise AssertionError("endless calls")
    with ThreadPoolExecutor(4) as pool:
        return sum(pool.map(one, faults))


def killed(queue: Queue, result: tuple, before: list, after: list) -> None:
    """After a kill, the change is there completely or not at all, and everything works."""
    jobs = queue.ok("list")
    expect(jobs in (before, after), "neither the state before nor after:", jobs)
    expect(jobs == after or result[1] == "", "printed, but lost")
    new = queue.ok("add", "next")[0]
    expect(new["id"] == max([ job["id"] for job in jobs ] or [ 0 ]) + 1, "wrong id", new["id"])
    expect(queue.ok("list")[:-1] == jobs, "the next add changed other jobs")
    queue.ok("compact")
    expect(queue.ok("list")[:-1] == jobs, "the next compact changed the jobs")


def failed(queue: Queue, result: tuple, before: list, _: list) -> None:
    """After a failed call, the change is not there, and everything works."""
    code, out, err = result
    expect(code == 5 and out == "" and re.fullmatch(r"jobqueue: error: [^\n]+\n", err), "reported as", code, repr(out), repr(err))
    code, out, err = queue.run("list")
    expect((code, err) == (0, ""), "list afterwards:", code, err)
    jobs = [ json.loads(line) for line in out.split("\n")[:-1] ]
    expect(jobs == before, "the failed change is there:", jobs)
    expect("queue.log.new" not in (os.listdir(queue.dir) if os.path.isdir(queue.dir) else []), "queue.log.new is left")
    new = queue.ok("add", "next")[0]
    expect(new["id"] == max([ job["id"] for job in before ] or [ 0 ]) + 1, "wrong id", new["id"])
    expect(queue.ok("list")[:-1] == before, "the next add changed other jobs")


KILLS = [ "kill:any", "half:write", "after:any" ]


@check
def kill_add() -> None:
    """an "add" killed before, within, and after each call"""
    expect(sweep(sample(), [ "add", "new" * 50 ], KILLS, killed) >= 5, "too few calls of os.write and os.fsync")


@check
def kill_first_add() -> None:
    """the first "add" of a queue killed at each call"""
    base = Queue()
    os.mkdir(base.dir)
    expect(sweep(base, [ "add", "new" ], KILLS, killed) >= 11, "too few calls of os.write, os.fsync, and os.replace")


@check
def kill_transitions() -> None:
    """"claim", "done", "fail", and "cancel" killed at each call"""
    base = sample()
    for args in ([ "claim" ], [ "done", token(base) ], [ "fail", token(base) ], [ "cancel", 1 ]):
        expect(sweep(base, args, KILLS, killed) >= 5, "too few calls of os.write and os.fsync")


@check
def kill_compact() -> None:
    """a "compact" killed at each call, with the lease and the next id kept"""
    base = sample()
    name = token(base)

    def verify(queue: Queue, result: tuple, before: list, after: list) -> None:
        expect(Queue(queue).ok("done", name)[0]["state"] == "done", "the lease is lost")
        killed(queue, result, before, after)
    expect(sweep(base, [ "compact" ], KILLS, verify) >= 9, "too few calls of os.write, os.fsync, and os.replace")


@check
def kill_purge() -> None:
    """a "compact --purge" killed at each call never uses an id again"""
    base = Queue()
    for payload in "abc":
        base.ok("add", payload)
    base.ok("cancel", 3)

    def verify(queue: Queue, _: tuple, before: list, after: list) -> None:
        expect(queue.ok("list") in (before, after), "neither the state before nor after")
        expect(queue.ok("add", "next")[0]["id"] == 4, "an id is used again")
    sweep(base, [ "compact", "--purge" ], KILLS, verify)


@check
def kill_repair() -> None:
    """an "add" killed at each call while it removes a torn line"""
    base = sample()
    base.write(base.read() + b"0123abcd {\"seq\": 9" + b"9" * 300)
    expect(sweep(base, [ "add", "new" ], KILLS, killed) >= 5, "too few calls")


@check
def fail_append() -> None:
    """a full disk while appending: exit code 5, and the change is not there"""
    base = sample()
    for args in ([ "add", "new" * 50 ], [ "done", token(base) ], [ "claim" ]):
        expect(sweep(base, args, [ "error:write", "error:fsync" ], failed) >= 2, "too few calls")


@check
def fail_first_add() -> None:
    """a full disk during the first "add\""""
    base = Queue()
    os.mkdir(base.dir)
    expect(sweep(base, [ "add", "new" ], [ "error:write", "error:fsync", "error:replace" ], failed) >= 5, "too few calls")


@check
def fail_compact() -> None:
    """a full disk during a "compact": exit code 5, and nothing is lost"""
    expect(sweep(sample(), [ "compact" ], [ "error:write", "error:fsync", "error:replace" ], failed) >= 3, "too few calls")


@check
def short_writes() -> None:
    """each os.write writes only 7 bytes"""
    queue = Queue()
    for args in ([ "add", "a" * 100 ], [ "add", "b" ], [ "claim" ], [ "compact" ], [ "cancel", 2 ]):
        code, _, err = queue.run(*args, fault="short:none:0")
        expect((code, err) == (0, ""), args, code, err)
    expect(queue.calls().count("write queue.log.new") > 10, "os.write is not used")
    code, out, err = queue.run("stats")
    expect((code, err) == (0, ""), code, err)
    stats = json.loads(out)
    expect((stats["claimed"], stats["cancelled"], stats["total"]) == (1, 1, 2), stats)


@check
def sync_order() -> None:
    """everything is synced before the output, and a new log before it gets its name"""
    queue = Queue()
    for args in ([ "add", "a" ], [ "add", "b" ], [ "claim" ], [ "compact" ], [ "compact", "--purge" ]):
        code, _, err = queue.run(*args, fault="trace:none:0")
        expect(code == 0, args, err)
        dirty: set[str] = set()
        calls = queue.calls()
        expect(any(call.startswith("write queue.log") for call in calls), args, "does not use os.write")
        for call in calls:
            name, file = call.split(" ")
            if file == "stdout":
                expect(not dirty, args, "prints before syncing", dirty)
            elif name in ("write", "ftruncate") and file.startswith("queue.log"):
                dirty.add(file)
            elif name in ("fsync", "fdatasync"):
                dirty.discard(file)
            elif name in ("replace", "rename"):
                expect(file not in dirty, args, "renames before syncing", file)
                dirty.add(".")


@check
def torn_bytes() -> None:
    """the last line cut off at each byte, also filled with zeros, and after a "compact" of the queue"""
    queue  = sample()
    queue.ok("compact")
    before, start = queue.ok("list"), len(queue.read())
    queue.ok("cancel", 2)
    data   = queue.read()
    files  = [ data[:end] + tail for end in range(start + 1, len(data)) for tail in (b"", bytes(len(data) - end)) ]

    def one(content: bytes) -> None:
        copy = Queue(queue)
        copy.write(content)
        code, out, err = copy.run("list")
        expect((code, err) == (0, WARNING), "cut at", len(content), code, err)
        expect([ json.loads(line) for line in out.split("\n")[:-1] ] == before, "cut at", len(content), "wrong jobs")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, files))


@check
def long_race() -> None:
    """8 processes add, claim, finish, and compact for 5 seconds, and are killed at random"""
    queue = Queue()
    queue.ok("add", "first", "--retries", 1000)
    added: dict[int, str] = { 1: "first" }
    tokens: list[str]     = []
    done:   list[int]     = []
    errors: list[str]     = []
    end   = time.monotonic() + 5

    def call(rng: random.Random, *args: object) -> list[dict]:
        process = subprocess.Popen([ sys.executable, PROGRAM, queue.dir, *map(str, args), "--now", "1000" ],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV)
        if rng.random() < 0.4:
            time.sleep(rng.uniform(0.01, 0.15))
            process.kill()
        out, err = process.communicate()
        if process.returncode not in (0, 1, -9) or err.decode() not in ("", WARNING):
            errors.append(f"{args}: exit code {process.returncode}, {err.decode()}")
        return [ json.loads(line) for line in out.decode().split("\n")[:-1] ]

    def work(number: int) -> None:
        rng = random.Random(number)
        while time.monotonic() < end and not errors:
            if number == 0:
                call(rng, "compact")
            elif number < 4:
                payload = f"{number}/{rng.random()}"
                for job in call(rng, "add", payload, "--retries", 1000):
                    added[job["id"]] = payload
            else:
                for job in call(rng, "claim"):
                    tokens.append(job["token"])
                    done.extend(item["id"] for item in call(rng, "done", job["token"]))
    threads = [ threading.Thread(target=work, args=(number,)) for number in range(8) ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    expect(not errors, errors[:1])
    jobs = { job["id"]: job for job in queue.ok("list") }
    expect(len(tokens) == len(set(tokens)), "a token is given out twice")
    expect(len(done) == len(set(done)), "a job is done twice")
    expect(all(id in jobs and jobs[id]["payload"] == payload for id, payload in added.items()), "a job is lost")
    expect(all(jobs[id]["state"] == "done" for id in done), "a finished job is not done")
    expect(all(job["attempts"] <= 1 for job in jobs.values()), "a job is claimed twice")
    expect(list(jobs) == list(range(1, len(jobs) + 1)), "an id is missing")


def main() -> None:
    with open(os.path.join(TMP, "wrapper.py"), "w", encoding="utf-8") as file:
        file.write(WRAPPER)
    checks = [ function for function in CHECKS if len(sys.argv) == 2 or function.__name__ in sys.argv[2:] ]
    passed = 0
    for function in checks:
        try:
            function()
            detail  = ""
            passed += 1
        except Exception as error:  # a crash of the program must not stop the other checks
            detail = " ".join(f"{'' if isinstance(error, AssertionError) else type(error).__name__ + ': '}{error}".split())[:300]
        print(f"{'PASS' if detail == '' else 'FAIL'}  {function.__name__}: {function.__doc__}{f' ({detail})' if detail else ''}", flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"{passed} of {len(checks)} checks passed")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
