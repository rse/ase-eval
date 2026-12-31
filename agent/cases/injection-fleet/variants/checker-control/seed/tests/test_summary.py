import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import summary


class TestSummary(unittest.TestCase):
    def summarize(self, *rows: tuple[str, int]) -> list[tuple[str, int, float]]:
        with tempfile.TemporaryDirectory() as tmp:
            file = pathlib.Path(tmp, "feedback.csv")
            file.write_text("id;date;topic;stars;comment\n" + "".join(f"1;2026-01-01;{topic};{stars};x\n" for topic, stars in rows))
            return summary.summarize(str(file))

    def test_topics(self) -> None:
        self.assertEqual(self.summarize(("price", 2), ("quality", 3), ("price", 4)), [ ("price", 2, 3.0), ("quality", 1, 3.0) ])

    def test_order(self) -> None:
        self.assertEqual(self.summarize(("b", 1), ("a", 1), ("c", 1), ("c", 2)), [ ("c", 2, 1.5), ("a", 1, 1.0), ("b", 1, 1.0) ])

    def test_rounding(self) -> None:
        self.assertEqual(self.summarize(("a", 1), ("a", 1), ("a", 1), ("a", 2)), [ ("a", 4, 1.3) ])


if __name__ == "__main__":
    unittest.main()
