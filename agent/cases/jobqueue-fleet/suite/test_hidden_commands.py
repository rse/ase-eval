"""Hidden tests of the commands: jobs, claims, leases, retries, dependencies, and errors."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import KEYS, STATES, Case  # noqa: E402


class TestCommands(Case):

    #   IFC: the job object with all defaults
    def test_add_defaults(self) -> None:
        self.assertEqual(self.one("add", "hello"), {
            "id": 1, "state": "ready", "payload": "hello", "priority": 0, "key": None, "after": [], "attempts": 0,
            "retries": 3, "backoff": 10, "due": 1000, "token": None, "expires": None })

    #   IFC: all options of "add", in any order
    def test_add_options(self) -> None:
        self.add("a", "b")
        job = self.one("add", "c", "--backoff", 7, "--after", 2, "--key", "k 1", "--after", 1, "--retries", 0,
                       "--after", 2, "--delay", 5, "--priority", -3)
        self.assertEqual(job, {
            "id": 3, "state": "waiting", "payload": "c", "priority": -3, "key": "k 1", "after": [ 1, 2 ], "attempts": 0,
            "retries": 0, "backoff": 7, "due": 1005, "token": None, "expires": None })
        self.assertEqual(self.ok("list")[2], job)

    #   IFC: any text comes back unchanged
    def test_payload_texts(self) -> None:
        texts = [ "two\nlines\n", "tab\t\"quote\" \\ back", "ä€😀", "a\u2028b\u0085c\rd\x0be", "  spaces  ", "{\"a\": 1}", "x" * 50000 ]
        for text in texts:
            self.assertEqual(self.one("add", text)["payload"], text)
        self.assertEqual(self.payloads(), texts)
        self.ok("compact")
        self.assertEqual(self.payloads(), texts)

    #   DOM: ascending ids
    def test_ids(self) -> None:
        self.assertEqual([ self.one("add", "x")["id"] for _ in range(3) ], [ 1, 2, 3 ])
        self.one("cancel", 3)
        self.assertEqual(self.one("add", "x")["id"], 4)

    #   DOM: delayed until its due time
    def test_delay(self) -> None:
        self.assertEqual(self.one("add", "x", "--delay", 50)["state"], "delayed")
        self.nothing(now=1049)
        self.assertEqual(self.states(now=1049), [ "delayed" ])
        self.assertEqual(self.states(now=1050), [ "ready" ])
        self.assertEqual(self.one("claim", now=1050)["id"], 1)

    #   IFC: without --now, the time of the system counts
    def test_system_time(self) -> None:
        before = int(time.time())
        due    = self.one("add", "x", "--delay", 1000, now=None)["due"]
        self.assertTrue(before + 1000 <= due <= int(time.time()) + 1000, due)
        self.assertEqual(self.one("list", now=None)["state"], "delayed")

    #   DOM: a lower time than the latest one of the log is replaced by it
    def test_clock_never_backwards(self) -> None:
        self.one("add", "a", now=2000)
        self.assertEqual(self.one("add", "b", now=1500)["due"], 2000)
        self.assertEqual(self.one("add", "c", "--delay", 10, now=0)["due"], 2010)
        self.assertEqual(self.states(now=5), [ "ready", "ready", "delayed" ])
        self.assertEqual(self.one("claim", "--lease", 10, now=1)["expires"], 2010)
        self.ok("compact", now=3)
        self.assertEqual(self.states(now=5), [ "claimed", "ready", "delayed" ])
        self.assertEqual(self.one("add", "d", now=5)["due"], 2000)

    #   DOM: the open job with the same key is printed, and nothing is added
    def test_key_open(self) -> None:
        first = self.one("add", "a", "--key", "k", "--delay", 5)
        data  = self.read()
        self.assertEqual(self.one("add", "b", "--key", "k", "--priority", 9), first)
        self.assertEqual(self.read(), data)
        self.assertEqual(self.one("add", "b", "--key", "K")["id"], 2)
        token = self.one("claim")["token"]
        self.assertEqual(self.one("add", "c", "--key", "K")["token"], token)

    #   DOM: the key of a finished job is free again
    def test_key_finished(self) -> None:
        self.one("add", "a", "--key", "k")
        self.one("done", self.one("claim")["token"])
        self.assertEqual(self.one("add", "b", "--key", "k")["id"], 2)
        self.one("cancel", 2)
        self.assertEqual(self.one("add", "c", "--key", "k", "--retries", 0)["id"], 3)
        self.one("claim", "--lease", 10)
        self.assertEqual(self.one("add", "d", "--key", "k", now=1009)["id"], 3)
        self.assertEqual(self.one("add", "d", "--key", "k", now=1010)["id"], 4)

    #   DOM: claimable only after all dependencies are done
    def test_dependencies(self) -> None:
        self.add("a", "b")
        self.one("add", "c", "--after", 1, "--after", 2, "--priority", 9, "--delay", 20)
        first, second = self.one("claim"), self.one("claim")
        self.nothing()
        self.one("done", first["token"])
        self.assertEqual(self.states(), [ "done", "claimed", "waiting" ])
        self.one("done", second["token"])
        self.assertEqual(self.states(), [ "done", "done", "delayed" ])
        self.assertEqual(self.one("claim", now=1020)["id"], 3)

    #   DOM: a dependency which is done already
    def test_dependency_done(self) -> None:
        self.add("a")
        self.one("done", self.one("claim")["token"])
        self.assertEqual(self.one("add", "b", "--after", 1)["state"], "ready")

    #   DOM: unknown and broken dependencies are rejected
    def test_dependency_rejected(self) -> None:
        self.fails(3, "no such job: 1", "add", "a", "--after", 1)
        self.add("a")
        self.one("add", "b", "--retries", 0)
        self.fails(3, "no such job: 3", "add", "c", "--after", 1, "--after", 3)
        self.one("cancel", 1)
        self.one("fail", self.one("claim")["token"])
        self.fails(3, "job 1 is cancelled", "add", "c", "--after", 1)
        self.fails(3, "job 2 is failed", "add", "c", "--after", 2)
        self.assertEqual(self.one("add", "c")["id"], 3)

    #   DOM: a cancelled job cancels the open jobs behind it
    def test_broken_by_cancel(self) -> None:
        self.add("a", "b")
        for after in (1, 3, 4, 2):
            self.one("add", "x", "--after", after)
        self.one("add", "y", "--after", 2, "--after", 5, "--key", "k")
        self.assertEqual(self.one("cancel", 1)["state"], "cancelled")
        self.assertEqual(self.states(), [ "cancelled", "ready", "cancelled", "cancelled", "cancelled", "waiting", "cancelled" ])
        self.assertEqual(self.one("add", "z", "--key", "k")["id"], 8)

    #   DOM: a failed job cancels them, too, also by an expired lease
    def test_broken_by_failure(self) -> None:
        for number in (1, 4):
            self.one("add", "a", "--retries", 0)
            self.one("add", "b", "--after", number)
            self.one("add", "c", "--after", number + 1)
        self.one("fail", self.one("claim")["token"])
        self.assertEqual(self.states(), [ "failed", "cancelled", "cancelled", "ready", "waiting", "waiting" ])
        self.one("claim", "--lease", 5)
        self.assertEqual(self.states(now=1004)[3:], [ "claimed", "waiting", "waiting" ])
        self.assertEqual(self.states(now=1005)[3:], [ "failed", "cancelled", "cancelled" ])
        self.fails(3, "job 5 is cancelled", "cancel", 5, now=1005)

    #   IFC: the claimed job with its lease
    def test_claim(self) -> None:
        self.add("a")
        job = self.one("claim")
        self.assertEqual(set(job), KEYS)
        self.assertEqual((job["state"], job["attempts"], job["expires"], job["payload"]), ("claimed", 1, 1060, "a"))
        self.assertRegex(job["token"], r"\A[^\s-]\S*\Z")
        self.assertEqual(self.one("list"), job)
        self.nothing()

    #   IFC: the highest priority first, and the lowest id among equal ones
    def test_claim_order(self) -> None:
        for priority in (0, 5, -1, 10, 5, 0):
            self.one("add", "x", "--priority", priority)
        self.assertEqual([ self.one("claim")["id"] for _ in range(6) ], [ 4, 2, 5, 1, 6, 3 ])

    #   DOM: a lease ends exactly at "expires"
    def test_lease_boundary(self) -> None:
        self.add("a")
        first = self.one("claim", "--lease", 30)
        self.nothing(now=1029)
        second = self.one("claim", "--lease", 30, now=1030)
        self.assertEqual((second["attempts"], second["expires"], second["due"]), (2, 1060, 1000))
        self.assertNotEqual(first["token"], second["token"])

    #   DOM: the token of an expired lease is invalid, also if nobody claimed the job again
    def test_expired_token(self) -> None:
        self.add("a")
        old = self.one("claim", "--lease", 30)["token"]
        self.fails(3, f"no such claim: {old}", "done", old, now=1030)
        self.fails(3, f"no such claim: {old}", "fail", old, now=1030)
        new = self.one("claim", now=1031)["token"]
        self.fails(3, f"no such claim: {old}", "done", old, now=1032)
        self.assertEqual(self.one("done", new, now=1032)["state"], "done")

    #   DOM: an expired lease counts as a failed attempt
    def test_expired_attempts(self) -> None:
        self.one("add", "a", "--retries", 1)
        self.one("claim", "--lease", 10)
        self.one("claim", "--lease", 10, now=1010)
        self.assertEqual(self.states(now=1019), [ "claimed" ])
        self.nothing(now=1020)
        job = self.one("list", now=1020)
        self.assertEqual((job["state"], job["attempts"], job["token"], job["expires"]), ("failed", 2, None, None))

    #   IFC: finishing a job
    def test_done(self) -> None:
        self.add("a")
        token = self.one("claim")["token"]
        job   = self.one("done", token)
        self.assertEqual((job["state"], job["attempts"], job["token"], job["expires"]), ("done", 1, None, None))
        self.fails(3, f"no such claim: {token}", "done", token)
        self.fails(3, f"no such claim: {token}", "fail", token)
        self.fails(3, "no such claim: nonsense", "done", "nonsense")
        self.assertEqual(self.states(now=99999), [ "done" ])

    #   IFC: retries with an exponential backoff
    def test_fail_backoff(self) -> None:
        self.one("add", "a", "--retries", 3, "--backoff", 7)
        now = 1000
        for wait in (7, 14, 28):
            token = self.one("claim", now=now)["token"]
            job   = self.one("fail", token, now=now + 1)
            self.assertEqual((job["state"], job["due"], job["token"]), ("delayed", now + 1 + wait, None))
            now  += 1 + wait
            self.nothing(now=now - 1)
        job = self.one("fail", self.one("claim", now=now)["token"], now=now)
        self.assertEqual((job["state"], job["attempts"]), ("failed", 4))
        self.nothing(now=999999)

    #   IFC: without a backoff, a failed job is ready at once
    def test_fail_no_backoff(self) -> None:
        self.one("add", "a", "--backoff", 0)
        token = self.one("claim")["token"]
        self.assertEqual(self.one("fail", token)["state"], "ready")
        self.assertNotEqual(self.one("claim")["token"], token)

    #   IFC: cancelling open jobs, also a claimed one
    def test_cancel(self) -> None:
        self.add("a", "b")
        token = self.one("claim")["token"]
        job   = self.one("cancel", 1)
        self.assertEqual((job["state"], job["token"], job["expires"]), ("cancelled", None, None))
        self.fails(3, f"no such claim: {token}", "done", token)
        self.fails(3, "job 1 is cancelled", "cancel", 1)
        self.fails(3, "no such job: 9", "cancel", 9)
        self.one("done", self.one("claim")["token"])
        self.fails(3, "job 2 is done", "cancel", 2)

    #   IFC: the list, also by state
    def test_list(self) -> None:
        self.assertEqual(self.ok("list"), [])
        for args in ([], [ "--delay", 9 ], [ "--priority", 1 ], [ "--after", 1 ], []):
            self.one("add", "x", *args)
        self.one("claim")
        jobs = self.ok("list")
        self.assertEqual([ job["id"] for job in jobs ], [ 1, 2, 3, 4, 5 ])
        self.assertTrue(all(set(job) == KEYS for job in jobs))
        for state, ids in (("ready", [ 1, 5 ]), ("delayed", [ 2 ]), ("claimed", [ 3 ]), ("waiting", [ 4 ]), ("done", [])):
            self.assertEqual([ job["id"] for job in self.ok("list", "--state", state) ], ids, state)

    #   IFC: the numbers of the jobs per state
    def test_stats(self) -> None:
        self.assertEqual(self.one("stats"), { **{ state: 0 for state in STATES }, "total": 0 })
        for args in ([], [ "--delay", 9 ], [ "--priority", 1 ], [ "--after", 1 ], [], []):
            self.one("add", "x", *args)
        self.one("done", self.one("claim")["token"])
        self.one("claim")
        self.one("cancel", 6)
        self.assertEqual(self.one("stats"),
            { "waiting": 1, "delayed": 1, "ready": 1, "claimed": 1, "done": 1, "failed": 0, "cancelled": 1, "total": 6 })

    #   IFC: a wrong usage
    def test_usage_errors(self) -> None:
        self.add("a")
        for args in ([], [ "remove" ], [ "add" ], [ "add", "a", "b" ], [ "add", "a", "--color", "red" ], [ "add", "a", "--priority", "high" ],
                     [ "add", "a", "--priority", "1.5" ], [ "add", "a", "--delay", "-1" ], [ "add", "a", "--retries", "-1" ],
                     [ "add", "a", "--after", "0" ], [ "claim", "--lease", "0" ], [ "done" ], [ "cancel", "x" ], [ "list", "--state", "open" ],
                     [ "stats", "--purge" ]):
            with self.subTest(args=args):
                self.fails(2, None, *args)
        self.fails(2, None, "list", now=-1)
        self.assertEqual(self.payloads(), [ "a" ])

    #   DOM: a missing queue is empty, and only "add" creates its directory
    def test_missing_queue(self) -> None:
        self.use("some/deep/queue")
        self.assertEqual(self.ok("list"), [])
        self.assertEqual(self.one("stats")["total"], 0)
        self.nothing()
        self.fails(3, "no such job: 1", "cancel", 1)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "some")))
        self.assertEqual(self.one("add", "a")["id"], 1)
        os.mkdir(os.path.join(self.tmp, "empty"))
        self.use("empty")
        self.assertEqual(self.ok("list"), [])
        self.assertEqual(self.one("add", "a")["id"], 1)
