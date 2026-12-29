"""The commands of the queue: each one reads the log under the lock, and appends its change."""

from __future__ import annotations

import contextlib
import time
from collections.abc import Iterator

from . import journal
from .model import Job, Model
from .storage import Storage


class Queue:
    """A queue at the time "now", or at the one of the system."""

    def __init__(self, path: str, now: int | None = None) -> None:
        self.storage = Storage(path)
        self.now     = now
        self.torn    = False            # whether an incomplete last line was ignored
        self.log:   journal.Journal | None = None
        self.model: Model                  = Model()

    @contextlib.contextmanager
    def _open(self, exclusive: bool = True) -> Iterator[None]:
        with self.storage.locked(exclusive):
            data = self.storage.read()
            if data is not None:
                self.log   = journal.decode(data)
                self.torn  = self.log.torn
                self.model = Model.load(self.log.records)
            self.model.advance(int(time.time()) if self.now is None else self.now)
            yield

    def _write(self, op: str, **values: object) -> dict:
        """Append the record of a command, and only then apply it."""
        if self.log is None:
            data = journal.encode(self.model.dump())
            self.storage.replace(data)
            self.log = journal.decode(data)
        record = { "op": op, "at": self.model.clock, **values }
        self.storage.append(journal.encode([ record ], len(self.log.records) + 1), self.log.length)
        return self.model.view(self.model.apply(record))

    def add(self, payload: str, priority: int, delay: int, after: list[int], key: str | None,
            retries: int, backoff: int) -> dict:
        """Add a job, unless there is an open one with its key."""
        self.storage.create()
        with self._open():
            job = self.model.find_key(key)
            if job is not None:
                return self.model.view(job)
            after = sorted(set(after))
            self.model.check_after(after)
            return self._write("add", job={ "id": self.model.next, "payload": payload, "priority": priority,
                "key": key, "after": after, "retries": retries, "backoff": backoff, "due": self.model.clock + delay })

    def claim(self, lease: int) -> dict | None:
        """Claim the next job, if there is a ready one."""
        with self._open():
            job = self.model.find_ready()
            return None if job is None else self._write("claim", id=job.id, expires=self.model.clock + lease)

    def finish(self, op: str, token: str) -> dict:
        """End a claim by "done" or "fail"."""
        with self._open():
            return self._write(op, id=self.model.find_token(token).id)

    def cancel(self, id: int) -> dict:
        """Cancel an open job."""
        with self._open():
            job: Job = self.model.find(id)
            self.model.check_open(job)
            return self._write("cancel", id=id)

    def list(self, state: str | None) -> list[dict]:
        """List the jobs, optionally only those in one state."""
        with self._open(exclusive=False):
            jobs = [ self.model.view(job) for _, job in sorted(self.model.jobs.items()) ]
            return [ job for job in jobs if state is None or job["state"] == state ]

    def stats(self) -> dict:
        """Count the jobs per state."""
        with self._open(exclusive=False):
            return self.model.stats()

    def compact(self, purge: bool) -> dict:
        """Rewrite the log with the current state only."""
        with self._open():
            if purge:
                self.model.purge()
            if self.log is not None:
                self.storage.replace(journal.encode(self.model.dump()))
            return self.model.stats()
