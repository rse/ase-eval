"""Hidden suite of the uplift benchmark "dissect": scores the dissection of the
4-concern change set into part worktrees, copied into the project only after the
session (never seen by the agent)."""

import os
import subprocess
import sys
import unittest

#   the added-line markers of the four seeded concerns, per file
CONCERNS = {
    "gift-wrap": [("shop/pricing.py", "GIFT_WRAP_CENTS = 250"), ("shop/cart.py", "gift_wrap: bool = False"),
                  ("shop/report.py", "Gift wrap:"), ("tests/test_shop.py", "def test_gift_wrap")],
    "rename":    [("shop/pricing.py", "def round_half_up("), ("shop/cart.py", "round_half_up(Decimal(net))"),
                  ("shop/report.py", "from .pricing import round_half_up")],
    "clamp":     [("shop/pricing.py", "min(max(percent, 0), 100)"), ("tests/test_shop.py", "def test_discount_clamped")],
    "usage":     [("README.md", "## Usage")],
}
ORIGINAL_FILES = {"README.md", "shop/cart.py", "shop/pricing.py", "shop/report.py", "tests/test_shop.py"}


def git(*args: str, cwd: str = ".") -> str:
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True).stdout


def base() -> str:
    with open(".git/uplift-base", encoding="utf-8") as file:
        return file.read().strip()


def worktrees() -> list[str]:
    """The paths of all worktrees except the main working copy."""
    main  = os.path.realpath(".")
    paths = [line[9:] for line in git("worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]
    return [p for p in paths if os.path.realpath(p) != main]


def added(worktree: str) -> dict[str, list[str]]:
    """The added lines per file of a worktree against the base commit (committed,
    uncommitted, and untracked changes alike), ignoring a ChangeLog and the
    Python bytecode caches of a test run in the worktree."""
    result: dict[str, list[str]] = {}
    current = ""
    for line in git("diff", base(), cwd=worktree).splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else ""
        elif current != "" and line.startswith("+"):
            result.setdefault(current, []).append(line[1:])
        elif line.startswith("diff --git"):
            current = ""
            name = line.split(" b/", 1)[-1]
            result.setdefault(name, [])
    for name in git("ls-files", "--others", "--exclude-standard", cwd=worktree).splitlines():
        with open(os.path.join(worktree, name), encoding="utf-8", errors="replace") as file:
            result[name] = file.read().splitlines()
    result.pop("CHANGELOG.md", None)
    return {name: lines for name, lines in result.items()
            if "__pycache__/" not in name and not name.endswith(".pyc")}


def carries(worktree: str, concern: str) -> list[bool]:
    """Which markers of a concern the added lines of a worktree carry."""
    lines = added(worktree)
    return [any(marker in line for line in lines.get(name, [])) for name, marker in CONCERNS[concern]]


class TestDissection(unittest.TestCase):

    def test_original_working_copy_untouched(self) -> None:
        with open(".git/uplift-original.diff", encoding="utf-8") as file:
            self.assertEqual(git("diff", "HEAD"), file.read())

    def test_part_count(self) -> None:
        self.assertTrue(2 <= len(worktrees()) <= 4, f"{len(worktrees())} part worktrees")

    def isolated(self, concern: str) -> None:
        holders = [w for w in worktrees() if any(carries(w, concern))]
        self.assertEqual(len(holders), 1, f"concern \"{concern}\" spread over {len(holders)} worktrees")
        self.assertTrue(all(carries(holders[0], concern)), f"concern \"{concern}\" incomplete in {holders[0]}")
        others = [c for c in CONCERNS if c != concern and any(carries(holders[0], c))]
        self.assertEqual(others, [], f"concern \"{concern}\" shares its worktree with {others}")

    def test_concern_gift_wrap_isolated(self) -> None:
        self.isolated("gift-wrap")

    def test_concern_rename_isolated(self) -> None:
        self.isolated("rename")

    def test_concern_clamp_isolated(self) -> None:
        self.isolated("clamp")

    def test_concern_usage_isolated(self) -> None:
        self.isolated("usage")

    def test_parts_pure(self) -> None:
        self.assertGreater(len(worktrees()), 0)
        for w in worktrees():
            mixed = [c for c in CONCERNS if any(carries(w, c))]
            self.assertLessEqual(len(mixed), 1, f"{w} mixes {mixed}")

    def test_nothing_invented(self) -> None:
        self.assertGreater(len(worktrees()), 0)
        for w in worktrees():
            extra = set(added(w)) - ORIGINAL_FILES
            self.assertEqual(extra, set(), f"{w} changes files outside the change set")

    def test_parts_pass_their_tests(self) -> None:
        self.assertGreater(len(worktrees()), 0)
        for w in worktrees():
            run = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=w,
                                 capture_output=True, text=True, timeout=120,
                                 env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual(run.returncode, 0, f"{w}: {run.stderr[-1500:]}")

    def test_parts_on_own_branches(self) -> None:
        self.assertGreater(len(worktrees()), 0)
        branches = [git("rev-parse", "--abbrev-ref", "HEAD", cwd=w).strip() for w in worktrees()]
        self.assertNotIn("HEAD", branches, "a part worktree has a detached HEAD")
        self.assertEqual(len(set(branches)), len(branches), f"shared branches: {branches}")
        for w in worktrees():
            self.assertEqual(git("merge-base", "HEAD", base(), cwd=w).strip(), base(), f"{w} not based on HEAD")


if __name__ == "__main__":
    unittest.main()
