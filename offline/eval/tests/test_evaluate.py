"""Metric tests with tiny made-up cases computed by hand."""
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluate_baselines as ev  # noqa: E402


class MetricTests(unittest.TestCase):
    def test_read_qrels(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "q.txt"
            path.write_text("v1 0 r1 2\nv1 0 r2 0\nv2 0 r1 1\n", encoding="utf-8")
            self.assertEqual(ev.read_qrels(path), {"v1": {"r1": 2, "r2": 0}, "v2": {"r1": 1}})

    def test_recall_relevant_outside_top_k(self):
        labels = {"a": 2, "b": 1, "c": 0, "d": 1}
        ranked = ["a", "c", "x", "b", "d"]
        self.assertAlmostEqual(ev.recall_at_k(ranked, labels, 2), 1 / 3)  # only a
        self.assertAlmostEqual(ev.recall_at_k(ranked, labels, 5), 1.0)

    def test_ndcg_perfect_and_unjudged(self):
        labels = {"a": 2, "b": 1}
        self.assertAlmostEqual(ev.ndcg_at_k(["a", "b", "x"], labels, 10), 1.0)
        self.assertEqual(ev.ndcg_at_k(["x", "y", "z"], labels, 10), 0.0)

    def test_ndcg_swapped(self):
        labels = {"a": 2, "b": 1}
        # ranking b, a: gains 1, 3 -> 1/log2(2) + 3/log2(3) = 1 + 1.8928
        # ideal a, b: gains 3, 1 -> 3 + 1/log2(3) = 3 + 0.6309
        expected = (1 + 3 / math.log2(3)) / (3 + 1 / math.log2(3))
        self.assertAlmostEqual(ev.ndcg_at_k(["b", "a"], labels, 10), expected)
        self.assertAlmostEqual(expected, 0.7967, places=3)

    def test_judged_share(self):
        labels = {"a": 0, "b": 2}
        self.assertAlmostEqual(ev.judged_at_k(["a", "x", "b", "y"], labels, 4), 0.5)
        self.assertAlmostEqual(ev.judged_at_k(["a", "x", "b", "y"], labels, 2), 0.5)
        self.assertEqual(ev.judged_at_k([], labels, 10), 0.0)


if __name__ == "__main__":
    unittest.main()
