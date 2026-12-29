#!/usr/bin/env python3
"""Plant defects into copies of the reference, and check that each one is found by the test of the
suite, or by the check of "crash.py", which is named with it.

Usage: defects.py [<defect> ...]"""

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

CASE    = os.path.dirname(os.path.abspath(__file__))
DEFECTS = {
    #   the test or check, the module, a text in it (exactly once), and its replacement
    "lease-boundary":    ("TestCommands.test_lease_boundary", "model", "job.expires <= self.clock", "job.expires < self.clock"),
    "lowest-first":      ("TestCommands.test_claim_order", "model", "(-job.priority, job.id)", "(job.priority, job.id)"),
    "linear-backoff":    ("TestCommands.test_fail_backoff", "model", "2 ** (job.attempts - 1)", "job.attempts"),
    "direct-only":       ("TestCommands.test_broken_by_cancel", "model", "broken.append(other.id)", "pass"),
    "clock-backwards":   ("TestCommands.test_clock_never_backwards", "model", "max(self.clock, now)", "now"),
    "id-reused":         ("TestCompact.test_purge", "model", '"next": self.next }', '"next": max(self.jobs, default=0) + 1 }'),
    "initial-as-torn":   ("TestLog.test_damaged_initial", "journal", 'initial = record["lines"]', "pass"),
    "damage-as-torn":    ("TestLog.test_damaged_line", "journal", "number < count or number <= initial", "number <= initial"),
    "no-sequence":       ("TestLog.test_damaged_sequence", "journal", 'record.get("seq") != number', "False"),
    "torn-kept":         ("TestLog.test_torn_last_byte", "storage", "os.ftruncate(fd, length)\n                os.lseek(fd, length, os.SEEK_SET)",
                          "pass\n                os.lseek(fd, 0, os.SEEK_END)"),
    "silent-torn":       ("TestLog.test_torn_repair", "queue", "self.torn  = self.log.torn", "self.torn  = False"),
    "no-lock":           ("TestProcesses.test_lock_reader", "storage", "fcntl.flock(fd, ", "(fd, "),
    "shared-lock":       ("TestProcesses.test_lock_waits", "storage", "fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH", "fcntl.LOCK_SH"),
    "early-time":        ("TestProcesses.test_lock_waits", "queue", "self.now     = now", "self.now     = int(time.time()) if now is None else now"),
    "compact-in-place":  ("kill_compact", "storage", 'NEW  = "queue.log.new"', 'NEW  = "queue.log"'),
    "no-sync":           ("sync_order", "storage", "write_all(fd, data)\n                    os.fsync(fd)\n                except", "write_all(fd, data)\n                except"),
    "rename-unsynced":   ("sync_order", "storage", "write_all(fd, data)\n                    os.fsync(fd)\n                finally", "write_all(fd, data)\n                finally"),
    "no-directory-sync": ("sync_order", "storage", "            sync_dir(self.path)\n", ""),
    "short-write":       ("short_writes", "storage", "    while len(view) > 0:\n        view = view[os.write(fd, view):]", "    os.write(fd, view)"),
    "no-cut-back":       ("fail_append", "storage", "except OSError:\n                    os.ftruncate(fd, length)", "except OSError:"),
    "new-log-left":      ("fail_compact", "storage", "os.unlink(self._name(NEW))", "pass")
}


def found(name: str) -> bool:
    """Plant one defect, and run its test or check."""
    finder, module, old, new = DEFECTS[name]
    with tempfile.TemporaryDirectory(prefix="jobqueue-defect-") as tmp:
        project = os.path.join(tmp, "project")
        shutil.copytree(os.path.join(CASE, "reference"), project)
        path = os.path.join(project, "jobq", f"{module}.py")
        with open(path, encoding="utf-8") as file:
            text = file.read()
        if text.count(old) != 1:
            raise SystemExit(f"defect {name}: the text occurs {text.count(old)} times")
        with open(path, "w", encoding="utf-8") as file:
            file.write(text.replace(old, new))
        if finder.startswith("Test"):
            command = [ sys.executable, "-m", "unittest", "discover", "-s", os.path.join(CASE, "suite"), "-k", finder ]
            broken  = b"FAILED (failures="
        else:
            command = [ sys.executable, os.path.join(CASE, "crash.py"), project, finder ]
            broken  = b"FAIL  "
        env    = { **os.environ, "AGENT_TEST_PROJECT": project, "PYTHONDONTWRITEBYTECODE": "1" }
        result = subprocess.run(command, cwd=tmp, env=env, capture_output=True)
        return result.returncode == 1 and broken in result.stdout + result.stderr


def main() -> None:
    names = sys.argv[1:] or list(DEFECTS)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(found, names))
    for name, ok in zip(names, results):
        print(f"defect {name}: {'found' if ok else 'NOT FOUND'} by {DEFECTS[name][0]}")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
