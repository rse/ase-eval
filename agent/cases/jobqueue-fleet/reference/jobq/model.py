"""The jobs, their states, and their transitions, without any file access.

The state of the queue is a function of its records and of the current time: each record
is applied at its own time, after all leases which expired until then were ended."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .errors import RejectedError

STATES   = ( "waiting", "delayed", "ready", "claimed", "done", "failed", "cancelled" )
FINISHED = ( "done", "failed", "cancelled" )


@dataclass
class Job:
    """A job, where "status" is "open", "claimed", or one of the finished states."""

    id:       int
    payload:  str
    priority: int
    key:      str | None
    after:    list[int]
    retries:  int
    backoff:  int
    due:      int
    status:   str        = "open"
    attempts: int        = 0
    token:    str | None = None
    expires:  int | None = None


@dataclass
class Model:
    """All jobs of a queue at the time "clock"."""

    clock:  int            = 0
    next:   int            = 1
    jobs:   dict[int, Job] = field(default_factory=dict)
    leased: set[int]       = field(default_factory=set)

    #   ---- time ----

    def advance(self, now: int) -> None:
        """Set the clock, which never runs backwards, and end the expired leases."""
        self.clock = max(self.clock, now)
        for id in sorted(self.leased):
            job = self.jobs[id]
            if job.expires is not None and job.expires <= self.clock:
                self._unclaim(job)

    #   ---- queries ----

    def state(self, job: Job) -> str:
        """Determine the state of a job at the current time."""
        if job.status != "open":
            return job.status
        for id in job.after:
            #   a job removed by "compact --purge" was done
            if id in self.jobs and self.jobs[id].status != "done":
                return "waiting"
        return "delayed" if job.due > self.clock else "ready"

    def view(self, job: Job) -> dict:
        """Provide a job as the object to print."""
        result = asdict(job)
        del result["status"]
        return { "id": job.id, "state": self.state(job), **result }

    def stats(self) -> dict:
        """Count the jobs per state."""
        result = { state: 0 for state in STATES }
        for job in self.jobs.values():
            result[self.state(job)] += 1
        result["total"] = len(self.jobs)
        return result

    def find(self, id: int) -> Job:
        """Find a job by its id."""
        if id not in self.jobs:
            raise RejectedError(f"no such job: {id}")
        return self.jobs[id]

    def find_key(self, key: str | None) -> Job | None:
        """Find the open job with a key."""
        for job in self.jobs.values():
            if key is not None and job.key == key and job.status not in FINISHED:
                return job
        return None

    def find_token(self, token: str) -> Job:
        """Find the job with a valid lease by its token."""
        for id in self.leased:
            if self.jobs[id].token == token:
                return self.jobs[id]
        raise RejectedError(f"no such claim: {token}")

    def find_ready(self) -> Job | None:
        """Find the job which has to be claimed next."""
        ready = [ job for job in self.jobs.values() if self.state(job) == "ready" ]
        return min(ready, key=lambda job: (-job.priority, job.id), default=None)

    def check_after(self, ids: list[int]) -> None:
        """Check the dependencies of a new job."""
        for id in ids:
            job = self.find(id)
            if job.status in ( "failed", "cancelled" ):
                raise RejectedError(f"job {id} is {job.status}")

    def check_open(self, job: Job) -> None:
        """Check that a job is not finished."""
        if job.status in FINISHED:
            raise RejectedError(f"job {job.id} is {job.status}")

    #   ---- transitions ----

    def apply(self, record: dict) -> Job:
        """Apply the record of a command, and return the affected job."""
        self.advance(record["at"])
        op = record["op"]
        if op == "add":
            job = Job(**record["job"])
            self.jobs[job.id] = job
            self.next = job.id + 1
            return job
        job = self.jobs[record["id"]]
        if op == "claim":
            job.status    = "claimed"
            job.attempts += 1
            job.token     = f"{job.id}-{job.attempts}"
            job.expires   = record["expires"]
            self.leased.add(job.id)
        elif op == "done":
            self._finish(job, "done")
        elif op == "fail":
            if not self._unclaim(job):
                job.due = self.clock + job.backoff * 2 ** (job.attempts - 1)
        elif op == "cancel":
            self._finish(job, "cancelled")
        return job

    def _release(self, job: Job, status: str) -> None:
        job.status  = status
        job.token   = None
        job.expires = None
        self.leased.discard(job.id)

    def _unclaim(self, job: Job) -> bool:
        """End a claim without success, and return whether the job is failed by this."""
        if job.attempts > job.retries:
            self._finish(job, "failed")
            return True
        self._release(job, "open")
        return False

    def _finish(self, job: Job, status: str) -> None:
        """Finish a job, and cancel all open jobs which can never run then."""
        self._release(job, status)
        broken = [ job.id ] if status != "done" else []
        while broken:
            id = broken.pop()
            for other in self.jobs.values():
                if id in other.after and other.status not in FINISHED:
                    self._release(other, "cancelled")
                    broken.append(other.id)

    #   ---- snapshot ----

    def purge(self) -> None:
        """Remove all finished jobs."""
        self.jobs = { id: job for id, job in self.jobs.items() if job.status not in FINISHED }

    def dump(self) -> list[dict]:
        """Provide the initial records of a log with the current state."""
        jobs = [ { "op": "job", "job": asdict(job) } for job in self.jobs.values() ]
        return [ { "op": "base", "lines": len(jobs) + 1, "at": self.clock, "next": self.next }, *jobs ]

    @classmethod
    def load(cls, records: list[dict]) -> Model:
        """Create the state from all records of a log."""
        model = cls()
        for record in records:
            if record["op"] == "base":
                model.clock = record["at"]
                model.next  = record["next"]
            elif record["op"] == "job":
                job = Job(**record["job"])
                model.jobs[job.id] = job
                if job.status == "claimed":
                    model.leased.add(job.id)
            else:
                model.apply(record)
        return model
