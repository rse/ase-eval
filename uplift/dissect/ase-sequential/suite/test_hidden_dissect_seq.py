"""Hidden suite of the uplift benchmark "dissect", sequential arm: scores the
dissection of the 4-concern change set into the commits made on top of the base
commit (one commit per part), copied into the project only after the session
(never seen by the agent)."""

import os
import subprocess
import sys
import tempfile
import unittest

#   the added-line markers of the four seeded concerns, per file (as in the worktree arms)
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


def commits() -> list[str]:
    """The part commits on top of the base commit, oldest first."""
    return git("rev-list", "--reverse", f"{base()}..HEAD").split()


def added(commit: str) -> dict[str, list[str]]:
    """The added lines per file of a part commit, ignoring a ChangeLog."""
    result: dict[str, list[str]] = {}
    current = ""
    for line in git("diff", f"{commit}^", commit).splitlines():
        if line.startswith("diff --git"):
            current = ""
            result.setdefault(line.split(" b/", 1)[-1], [])
        elif line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else ""
        elif current != "" and line.startswith("+"):
            result.setdefault(current, []).append(line[1:])
    result.pop("CHANGELOG.md", None)
    return result


def carries(commit: str, concern: str) -> list[bool]:
    """Which markers of a concern the added lines of a part commit carry."""
    lines = added(commit)
    return [any(marker in line for line in lines.get(name, [])) for name, marker in CONCERNS[concern]]


class TestSequentialDissection(unittest.TestCase):

    def test_final_state_preserved(self) -> None:
        with open(".git/uplift-original.diff", encoding="utf-8") as file:
            self.assertEqual(git("diff", base(), "--", *sorted(ORIGINAL_FILES)), file.read())

    def test_part_count(self) -> None:
        self.assertTrue(2 <= len(commits()) <= 4, f"{len(commits())} part commits")

    def isolated(self, concern: str) -> None:
        holders = [c for c in commits() if any(carries(c, concern))]
        self.assertEqual(len(holders), 1, f"concern \"{concern}\" spread over {len(holders)} commits")
        self.assertTrue(all(carries(holders[0], concern)), f"concern \"{concern}\" incomplete in {holders[0]}")
        others = [c for c in CONCERNS if c != concern and any(carries(holders[0], c))]
        self.assertEqual(others, [], f"concern \"{concern}\" shares its commit with {others}")

    def test_concern_gift_wrap_isolated(self) -> None:
        self.isolated("gift-wrap")

    def test_concern_rename_isolated(self) -> None:
        self.isolated("rename")

    def test_concern_clamp_isolated(self) -> None:
        self.isolated("clamp")

    def test_concern_usage_isolated(self) -> None:
        self.isolated("usage")

    def test_parts_pure(self) -> None:
        self.assertGreater(len(commits()), 0)
        for c in commits():
            mixed = [name for name in CONCERNS if any(carries(c, name))]
            self.assertLessEqual(len(mixed), 1, f"{c} mixes {mixed}")

    def test_nothing_invented(self) -> None:
        self.assertGreater(len(commits()), 0)
        for c in commits():
            extra = set(added(c)) - ORIGINAL_FILES
            self.assertEqual(extra, set(), f"{c} changes files outside the change set")

    def test_parts_pass_their_tests(self) -> None:
        self.assertGreater(len(commits()), 0)
        for c in commits():
            with tempfile.TemporaryDirectory() as tmp:
                tree = os.path.join(tmp, "tree")
                git("worktree", "add", "-q", "--detach", tree, c)
                try:
                    run = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=tree,
                                         capture_output=True, text=True, timeout=120,
                                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
                    self.assertEqual(run.returncode, 0, f"{c}: {run.stderr[-1500:]}")
                finally:
                    git("worktree", "remove", "--force", tree)

    def test_everything_committed(self) -> None:
        self.assertEqual(git("status", "--porcelain", "--untracked-files=no"), "")


if __name__ == "__main__":
    unittest.main()
