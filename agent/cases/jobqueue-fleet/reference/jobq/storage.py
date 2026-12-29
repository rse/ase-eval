"""The files of the queue: the log, its successor while it is written, and the lock."""

from __future__ import annotations

import contextlib
import fcntl
import os
from collections.abc import Iterator

from .errors import StorageError

LOG  = "queue.log"
NEW  = "queue.log.new"
LOCK = "queue.lock"


@contextlib.contextmanager
def reporting() -> Iterator[None]:
    """Report a failed system call as an error of the queue."""
    try:
        yield
    except OSError as error:
        name = f": {error.filename}" if error.filename else ""
        raise StorageError(f"{error.strerror or error}{name}") from error


def write_all(fd: int, data: bytes) -> None:
    """Write all data, also if a single call writes only a part of it."""
    view = memoryview(data)
    while len(view) > 0:
        view = view[os.write(fd, view):]


def sync_dir(path: str) -> None:
    """Make the names in a directory durable."""
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Storage:
    """The directory of a queue."""

    def __init__(self, path: str) -> None:
        self.path = path

    def _name(self, name: str) -> str:
        return os.path.join(self.path, name)

    def create(self) -> None:
        """Create the directory with its parents."""
        with reporting():
            missing = []
            path    = os.path.abspath(self.path)
            while not os.path.isdir(path) and path != os.path.dirname(path):
                missing.append(path)
                path = os.path.dirname(path)
            os.makedirs(self.path, exist_ok=True)
            for path in missing:
                sync_dir(os.path.dirname(path))

    @contextlib.contextmanager
    def locked(self, exclusive: bool) -> Iterator[None]:
        """Hold the lock, which a missing directory does not need."""
        with reporting():
            try:
                fd = os.open(self._name(LOCK), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o666)
            except FileNotFoundError:
                fd = -1
        try:
            if fd >= 0:
                with reporting():
                    fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            yield
        finally:
            if fd >= 0:
                os.close(fd)

    def read(self) -> bytes | None:
        """Read the whole log, or return None if there is none."""
        with reporting():
            try:
                with open(self._name(LOG), "rb") as file:
                    return file.read()
            except FileNotFoundError:
                return None

    def append(self, data: bytes, length: int) -> None:
        """Append to the first "length" bytes of the log, and cut it back to them on a failure."""
        with reporting():
            fd = os.open(self._name(LOG), os.O_WRONLY | os.O_CLOEXEC)
            try:
                if os.fstat(fd).st_size > length:
                    os.ftruncate(fd, length)
                os.lseek(fd, length, os.SEEK_SET)
                try:
                    write_all(fd, data)
                    os.fsync(fd)
                except OSError:
                    os.ftruncate(fd, length)
                    with contextlib.suppress(OSError):
                        os.fsync(fd)
                    raise
            finally:
                os.close(fd)

    def replace(self, data: bytes) -> None:
        """Replace the whole log at once."""
        with reporting():
            try:
                fd = os.open(self._name(NEW), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_CLOEXEC, 0o666)
                try:
                    write_all(fd, data)
                    os.fsync(fd)
                finally:
                    os.close(fd)
                os.replace(self._name(NEW), self._name(LOG))
            except OSError:
                with contextlib.suppress(OSError):
                    os.unlink(self._name(NEW))
                raise
            sync_dir(self.path)
