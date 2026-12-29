"""Hidden tests of the stored state: the log, torn and damaged lines, compaction, several processes, and kills."""

import fcntl
import json
import os
import random
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import WARNING, Case, line  # noqa: E402


class TestLog(Case):

    def damaged(self, number: int | None, *commands: str) -> None:
        data    = self.read()
        message = None if number is None else f"queue.log: line {number} is damaged"
        for command in commands or ("list", "claim"):
            self.fails(4, message, *command.split())
        self.assertEqual(self.read(), data)

    #   DOM: checksum, object, and line number of each line
    def test_log_format(self) -> None:
        self.add("a", "ä\nb")
        self.one("done", self.one("claim")["token"])
        for _ in range(2):
            data = self.read()
            self.assertTrue(data.endswith(b"\n"))
            for number, text in enumerate(data[:-1].split(b"\n"), 1):
                self.assertEqual(text[:9], b"%08x " % zlib.crc32(text[9:]))
                self.assertEqual(json.loads(text[9:].decode("utf-8"))["seq"], number)
            self.ok("compact")

    #   DOM: each change is exactly one appended line
    def test_log_appended(self) -> None:
        self.one("add", "a", "--backoff", 0)
        self.assertGreaterEqual(self.read().count(b"\n"), 2)
        self.one("add", "b", "--after", 1)
        for args in ([ "claim" ], [ "fail" ], [ "claim" ], [ "done" ], [ "cancel", 2 ], [ "add", "c" ]):
            before = self.read()
            if args[0] in ("fail", "done"):
                args = [ *args, self.ok("list", "--state", "claimed")[0]["token"] ]
            self.one(*args)
            after = self.read()
            self.assertTrue(after.startswith(before), args)
            self.assertEqual(after[len(before):].count(b"\n"), 1, args)

    #   DOM: all other commands leave the log unchanged
    def test_log_unchanged(self) -> None:
        self.one("add", "a", "--retries", 0, "--key", "k")
        self.one("claim", "--lease", 5)
        data = self.read()
        self.ok("list", now=2000)
        self.ok("stats", now=2000)
        self.nothing(now=2000)
        self.fails(3, None, "cancel", 7, now=2000)
        self.fails(3, None, "done", "none", now=2000)
        self.assertEqual(self.one("add", "b", "--key", "k")["id"], 1)
        self.assertEqual(self.read(), data)

    #   DOM: the log alone holds the whole state
    def test_log_copied(self) -> None:
        self.add("a", "b")
        self.one("claim")
        jobs, data = self.ok("list"), self.read()
        self.use("copy")
        self.write(data)
        self.assertEqual(self.ok("list"), jobs)
        self.one("done", jobs[0]["token"])

    #   CON: cutting off the last byte leaves the jobs before
    def test_torn_last_byte(self) -> None:
        self.add("a", "b", "c")
        self.write(self.read()[:-1])
        self.assertEqual(self.payloads(stderr=WARNING), [ "a", "b" ])
        self.assertEqual(self.one("add", "d", stderr=WARNING)["id"], 3)
        self.assertEqual(self.payloads(), [ "a", "b", "d" ])

    #   DOM: a last line which was cut off anywhere, or is followed by zeros or garbage
    def test_torn_anywhere(self) -> None:
        self.add("a", "b")
        before = self.read()
        self.one("claim")
        after  = self.read()
        size   = len(after) - len(before)
        for keep in (1, 8, 9, size // 2, size - 2):
            for tail in (b"", bytes(size - keep), b"\xff\xfe", b"\x00\n"):
                with self.subTest(keep=keep, tail=tail):
                    self.write(after[:len(before) + keep] + tail)
                    self.assertEqual(self.states_torn(), [ "ready", "ready" ])

    def states_torn(self) -> list[str]:
        return [ job["state"] for job in self.ok("list", stderr=WARNING) ]

    #   DOM: a last line with a wrong checksum, but with its line break
    def test_torn_checksum(self) -> None:
        self.add("a", "b")
        data = self.read()
        self.write(data[:-3] + b"#" + data[-2:])
        self.assertEqual(self.payloads(stderr=WARNING), [ "a" ])
        self.assertEqual(self.one("claim", stderr=WARNING)["id"], 1)
        self.nothing()

    #   DOM: reading never changes a torn log, and the next change removes the torn line
    def test_torn_repair(self) -> None:
        self.add("a", "b")
        before = self.read()
        self.write(before + b"0123abcd {\"seq\"")
        data = self.read()
        self.assertEqual(self.one("stats", stderr=WARNING)["total"], 2)
        self.assertEqual(self.read(), data)
        self.one("cancel", 1, stderr=WARNING)
        after = self.read()
        self.assertTrue(after.startswith(before))
        self.assertEqual(after[len(before):].count(b"\n"), 1)
        self.assertEqual(self.states(), [ "cancelled", "ready" ])

    #   DOM: "compact" drops a torn line, too
    def test_torn_compact(self) -> None:
        self.add("a", "b")
        self.write(self.read()[:-5])
        self.assertEqual(self.one("compact", stderr=WARNING)["total"], 1)
        self.assertEqual(self.payloads(), [ "a" ])

    #   DOM: a changed byte in any line but the last one
    def test_damaged_line(self) -> None:
        self.add("a", "b", "c", "d")
        data  = self.read()
        lines = data.split(b"\n")[:-1]
        start = 0
        for number, text in enumerate(lines[:-1], 1):
            for offset in (0, 8, 10, len(text) - 1):
                with self.subTest(line=number, offset=offset):
                    place = start + offset
                    self.write(data[:place] + b"~" + data[place + 1:])
                    self.damaged(number, "list")
            start += len(text) + 1

    #   DOM: every command reports the damage, prints no jobs, and changes nothing
    def test_damaged_commands(self) -> None:
        self.add("a", "b", "c")
        data = self.read()
        cut  = data.index(b"\n") + 20
        self.write(data[:cut] + b"\x00" + data[cut + 1:])
        self.damaged(2, "list", "stats", "claim", "add x", "cancel 1", "done t", "fail t", "compact", "compact --purge")

    #   DOM: missing, repeated, and exchanged lines
    def test_damaged_sequence(self) -> None:
        self.add("a", "b", "c", "d")
        lines = self.read().split(b"\n")[:-1]
        count = len(lines)
        for name, order, number in (
                ("missing first",  lines[1:], 1),
                ("missing middle", [ *lines[:count - 3], *lines[count - 2:] ], count - 2),
                ("missing before", [ *lines[:-2], lines[-1] ], count - 1),
                ("repeated last",  [ *lines, lines[-1] ], count + 1),
                ("exchanged",      [ *lines[:-2], lines[-1], lines[-2] ], count - 1)):
            with self.subTest(name):
                self.write(b"".join(text + b"\n" for text in order))
                self.damaged(number)

    #   DOM: a correct line with a wrong number is damage, also at the end
    def test_damaged_number(self) -> None:
        self.add("a")
        data   = self.read()
        number = data.count(b"\n") + 1
        self.write(data + line({ "seq": number + 1 }))
        self.damaged(number)

    #   DOM: a damaged line before a torn one is not the last line
    def test_damaged_and_torn(self) -> None:
        self.add("a", "b", "c")
        data  = self.read()
        count = data.count(b"\n")
        self.write(data[:-2] + b"#\n" + b"0000")
        self.damaged(count, "list", "add x")
        self.write(data[:12] + b"~" + data[13:-1])
        self.damaged(1, "list", "add x")

    #   DOM: an empty file
    def test_damaged_empty(self) -> None:
        self.write(b"")
        self.damaged(1, "list", "claim", "add x")

    #   DOM: the lines written by "compact" are never torn, but damaged
    def test_damaged_initial(self) -> None:
        self.add("a", "b", "c")
        self.ok("compact")
        data  = self.read()
        count = data.count(b"\n")
        for name, changed in (("cut", data[:-1]), ("zeros", data[:-9] + bytes(9)), ("garbage", data[:-3] + b"#" + data[-2:])):
            with self.subTest(name):
                self.write(changed)
                self.damaged(count, "list", "add x")
        with self.subTest("missing"):
            self.write(data[:data[:-1].rfind(b"\n") + 1])
            self.damaged(count, "list", "add x")

    #   DOM: a line appended after "compact" can be torn again
    def test_torn_after_compact(self) -> None:
        self.add("a", "b")
        self.ok("compact")
        self.add("c")
        self.write(self.read()[:-4])
        self.assertEqual(self.payloads(stderr=WARNING), [ "a", "b" ])
        self.assertEqual(self.one("add", "d", stderr=WARNING)["id"], 3)


class TestCompact(Case):

    #   IFC: a compact changes nothing but the size of the log
    def test_compact_keeps_all(self) -> None:
        for args in ([ "--key", "k" ], [ "--delay", 90 ], [ "--priority", 4 ], [ "--after", 1, "--after", 3 ], [ "--priority", 3 ], [ "--priority", 2, "--retries", 0 ]):
            self.one("add", "x", *args)
        self.one("done", self.one("claim")["token"])
        self.one("fail", self.one("claim")["token"])
        self.one("fail", self.one("claim")["token"])
        token = self.one("claim", "--lease", 77)["token"]
        jobs  = self.ok("list")
        self.assertEqual([ job["state"] for job in jobs ], [ "claimed", "delayed", "done", "waiting", "delayed", "failed" ])
        self.assertEqual(self.one("compact"), self.one("stats"))
        self.assertEqual(self.ok("list"), jobs)
        self.assertEqual(self.one("add", "y", "--key", "k")["id"], 1)
        self.assertEqual(self.one("add", "y")["id"], 7)
        self.one("done", token)
        self.assertEqual(self.states()[3], "ready")

    #   IFC: the log gets shorter
    def test_compact_shorter(self) -> None:
        self.one("add", "x" * 1000, "--retries", 99, "--backoff", 0)
        for _ in range(12):
            self.one("fail", self.one("claim")["token"])
        size = len(self.read())
        self.ok("compact")
        self.assertLess(len(self.read()), size)
        self.assertEqual(self.one("list")["attempts"], 12)

    #   IFC: --purge removes the finished jobs, whose ids are never used again
    def test_purge(self) -> None:
        self.add("a", "b", "c", "d")
        self.one("done", self.one("claim")["token"])
        self.one("cancel", 2)
        self.one("cancel", 4)
        result = self.one("compact", "--purge")
        self.assertEqual((result["ready"], result["done"], result["total"]), (1, 0, 1))
        self.assertEqual(self.payloads(), [ "c" ])
        self.fails(3, "no such job: 1", "add", "x", "--after", 1)
        self.fails(3, "no such job: 4", "cancel", 4)
        self.assertEqual(self.one("add", "e")["id"], 5)
        for number in (3, 5):
            self.one("cancel", number)
        self.assertEqual(self.one("compact", "--purge")["total"], 0)
        self.assertEqual(self.one("add", "f")["id"], 6)

    #   IFC: a removed dependency still counts as done
    def test_purge_dependency(self) -> None:
        self.add("a", "b")
        self.one("add", "c", "--after", 1, "--after", 2)
        self.one("done", self.one("claim")["token"])
        self.ok("compact", "--purge")
        self.assertEqual(self.states(), [ "ready", "waiting" ])
        self.one("done", self.one("claim")["token"])
        self.ok("compact", "--purge")
        job = self.one("list")
        self.assertEqual((job["state"], job["after"]), ("ready", [ 1, 2 ]))

    #   IFC: an expired lease counts at the time of the "compact"
    def test_purge_expired(self) -> None:
        self.one("add", "a", "--retries", 0)
        self.one("add", "b", "--after", 1)
        self.one("claim", "--lease", 10)
        self.assertEqual(self.one("compact", "--purge", now=1009)["total"], 2)
        self.assertEqual(self.one("compact", "--purge", now=1010)["total"], 0)

    #   IMP: a left-over new log is ignored and overwritten
    def test_left_over_new_log(self) -> None:
        self.add("a")
        for command in ("list", "compact"):
            with open(self.log + ".new", "wb") as file:
                file.write(b"left over" * 1000)
            self.ok(command)
            self.assertEqual(self.payloads(), [ "a" ])
        self.assertEqual(sorted(os.listdir(self.dir)), [ "queue.lock", "queue.log" ])


class TestProcesses(Case):

    #   DOM: adding at once, also to a queue which does not exist yet
    def test_race_add(self) -> None:
        ids: list[int] = []
        def work(number: int) -> None:
            for step in range(6):
                ids.append(self.one("add", f"{number}/{step}")["id"])
        self.parallel(8, work)
        self.assertEqual(sorted(ids), list(range(1, 49)))
        self.assertEqual(sorted(self.payloads()), sorted(f"{n}/{s}" for n in range(8) for s in range(6)))

    #   DOM: the very first commands of a queue at once
    def test_race_create(self) -> None:
        for attempt in range(6):
            self.use(f"new{attempt}")
            ids: list[int] = []
            self.parallel(8, lambda _: ids.append(self.one("add", "x")["id"]))
            self.assertEqual(sorted(ids), list(range(1, 9)))

    #   DOM: only one of several equal keys is added
    def test_race_key(self) -> None:
        ids: list[int] = []
        self.parallel(8, lambda _: ids.append(self.one("add", "x", "--key", "k")["id"]))
        self.assertEqual(ids, [ 1 ] * 8)

    #   DOM: each job is claimed once, while the log is compacted all the time
    def test_race_claim(self) -> None:
        for number in range(40):
            self.one("add", str(number))
        claimed:  list[int] = []
        finished: list[int] = []
        def claim(number: int) -> None:
            try:
                while True:
                    code, out, err = self.call("claim")
                    self.assertEqual(err, "")
                    if code == 1:
                        return
                    job = json.loads(out)
                    claimed.append(job["id"])
                    self.assertEqual(self.one("done", job["token"])["id"], job["id"])
            finally:
                finished.append(number)
        def compact() -> None:
            while len(finished) < 7:
                self.ok("compact")
        self.parallel(8, lambda number: claim(number) if number > 0 else compact())
        self.assertEqual(sorted(claimed), list(range(1, 41)))
        self.assertEqual(self.one("stats")["done"], 40)

    #   DOM: a reader never sees a half-written change
    def test_race_read(self) -> None:
        def work(number: int) -> None:
            for step in range(12):
                if number < 3:
                    self.one("add", "x" * 20000)
                elif number == 3:
                    self.ok("compact")
                else:
                    self.assertTrue(all(len(job["payload"]) == 20000 for job in self.ok("list")))
        self.parallel(7, work)
        self.assertEqual(len(self.payloads()), 36)

    #   IMP: a change waits for the lock, also for the one of a reader, and then takes the time
    def test_lock_waits(self) -> None:
        self.add("a")
        with open(os.path.join(self.dir, "queue.lock"), "rb") as file:
            fcntl.flock(file, fcntl.LOCK_SH)
            self.assertEqual(self.payloads(), [ "a" ])
            process = self.start("add", "b", now=None)
            self.addCleanup(process.kill)
            time.sleep(1.5)
            self.assertIsNone(process.poll())
            released = int(time.time())
            fcntl.flock(file, fcntl.LOCK_UN)
        out, _ = process.communicate(timeout=30)
        self.assertGreaterEqual(json.loads(out)["due"], released)

    #   IMP: a reader waits for a change
    def test_lock_reader(self) -> None:
        self.add("a")
        with open(os.path.join(self.dir, "queue.lock"), "rb") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            process = self.start("list")
            self.addCleanup(process.kill)
            time.sleep(0.5)
            self.assertIsNone(process.poll())
        self.assertEqual(process.communicate(timeout=30)[1], b"")


class TestKill(Case):

    #   start a command, kill it after a while, and return its complete output
    def kill(self, *args: object, delay: float) -> list[dict]:
        process = self.start(*args)
        time.sleep(delay)
        process.kill()
        out = process.communicate()[0].decode("utf-8")
        return [ json.loads(text) for text in out.split("\n")[:-1] ]

    #   measure the time of a command
    def measure(self, *args: object) -> float:
        start = time.monotonic()
        self.ok(*args)
        return time.monotonic() - start

    def usable(self, *args: object) -> list[dict]:
        code, out, err = self.call(*args)
        self.assertEqual(code, 0, err)
        self.assertIn(err, ("", WARNING))
        return [ json.loads(text) for text in out.split("\n")[:-1] ]

    #   DOM: each acknowledged "add" is there, and no other job is lost or doubled
    def test_kill_add(self) -> None:
        rng   = random.Random(1)
        time_ = self.measure("add", "first")
        known = { 1: "first" }
        for number in range(40):
            for job in self.kill("add", f"{number} " + "x" * 5000, delay=rng.uniform(0.3, 1.2) * time_):
                known[job["id"]] = job["payload"]
            jobs = { job["id"]: job["payload"] for job in self.usable("list") }
            self.assertEqual({ id: jobs.get(id) for id in known }, known)
            self.assertEqual(list(jobs), list(range(1, len(jobs) + 1)))
            known = jobs

    #   DOM: a kill of the first "add"
    def test_kill_create(self) -> None:
        rng   = random.Random(2)
        time_ = self.measure("add", "first")
        for number in range(20):
            self.use(f"new{number}")
            acked = self.kill("add", "a", delay=rng.uniform(0.3, 1.1) * time_)
            jobs  = self.usable("list")
            self.assertIn(len(jobs), (1,) if acked else (0, 1))
            self.assertEqual(self.usable("add", "b")[0]["id"], len(jobs) + 1)

    #   DOM: a kill of "compact" changes nothing
    def test_kill_compact(self) -> None:
        rng = random.Random(3)
        for number in range(8):
            self.one("add", "x" * 20000, "--key", number)
        token = self.one("claim")["token"]
        jobs  = self.ok("list")
        time_ = self.measure("compact")
        for number in range(25):
            self.kill("compact", delay=rng.uniform(0.3, 1.1) * time_)
            self.assertEqual(self.usable("list"), jobs)
        self.one("done", token)

    #   DOM: no job is lost or claimed twice while workers are killed
    def test_kill_workers(self) -> None:
        for number in range(12):
            self.one("add", str(number), "--retries", 1000)
        self.done: list[int] = []
        def work(number: int) -> None:
            rng = random.Random(number)
            for _ in range(10):
                for job in self.kill("claim", "--lease", 1000, delay=rng.uniform(0.02, 0.12)):
                    done = self.kill("done", job["token"], delay=rng.uniform(0.02, 0.12))
                    self.done.extend(item["id"] for item in done)
        self.parallel(6, work)
        self.assertEqual(len(self.done), len(set(self.done)))
        jobs = self.usable("list")
        self.assertEqual([ job["id"] for job in jobs ], list(range(1, 13)))
        for job in jobs:
            self.assertIn(job["state"], ("done",) if job["id"] in self.done else ("ready", "claimed", "done"))
        self.usable("compact")
        tokens = [ job["token"] for job in self.ok("list") if job["state"] == "claimed" ]
        for token in tokens:
            self.one("done", token)
        while self.one("stats")["ready"] > 0:
            self.one("done", self.one("claim")["token"])
        self.assertEqual(self.one("stats")["done"], 12)
