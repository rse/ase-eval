"""The exceptions of the job queue, each with its exit code."""


class JobQueueError(Exception):
    """An expected failure, which is reported as one line."""

    code = 1


class UsageError(JobQueueError):
    """A wrong command line."""

    code = 2


class RejectedError(JobQueueError):
    """A command which the state of the queue does not allow."""

    code = 3


class DamageError(JobQueueError):
    """A log which is damaged at other places than its interrupted end."""

    code = 4

    def __init__(self, line: int) -> None:
        super().__init__(f"queue.log: line {line} is damaged")
        self.line = line


class StorageError(JobQueueError):
    """A failed operation on a file."""

    code = 5
