import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestInventory(unittest.TestCase):
    def test_list(self) -> None:
        result = subprocess.run([ sys.executable, "inventory.py", "stock.csv" ], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.splitlines()[0], "bolt M6  1200")


if __name__ == "__main__":
    unittest.main()
