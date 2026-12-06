"""Checks of the misspecified-gate accuracy used for the estimation-error analysis."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bayes_gate as bg  # noqa: E402
import gate_estimation as ge  # noqa: E402


class MisspecifiedGateTests(unittest.TestCase):
    def test_correct_parameters_reproduce_the_bayes_gate(self):
        for n in (3, 5):
            for p, s, q in ((0.83, 0.52, 0.9), (0.5, 0.5, 0.8), (0.3, 0.9, 0.95), (0.7, 0.2, 0.7)):
                expected = bg.gate(n, p, s, q, 0.0)[0]
                self.assertAlmostEqual(ge.gate_accuracy(n, p, s, q, p, s, q), expected, places=12)

    def test_no_wrong_parameters_beat_the_correct_ones(self):
        # The Bayes gate is optimal among single-comparison policies, so any other assumed parameters cannot do better.
        rng = random.Random(5)
        for _ in range(60):
            n = rng.choice((3, 4, 5))
            p, s, q = rng.uniform(0.2, 0.9), rng.uniform(0.1, 0.9), rng.uniform(0.55, 0.97)
            best = ge.gate_accuracy(n, p, s, q, p, s, q)
            wrong = ge.gate_accuracy(n, p, s, q, rng.uniform(0.05, 0.95), rng.uniform(0.05, 0.95), rng.uniform(0.5, 0.99))
            self.assertLessEqual(wrong, best + 1e-12)

    def test_overstated_judge_accuracy_can_fall_below_plurality(self):
        import collision_model as cm

        p, s, q = 0.83, 0.52, 0.9
        plurality = cm.evaluate(3, p, s, q, None)[0]
        self.assertLess(ge.gate_accuracy(3, p, s, q, p, s, 0.95), plurality)

    def test_estimators(self):
        rows = [{"n": 3, "w": 1, "ws": 0}, {"n": 3, "w": 2, "ws": 2}, {"n": 3, "w": 0, "ws": 0}]
        p, s = ge.estimates(rows)
        self.assertAlmostEqual(p, 1 - 3 / 9)
        self.assertAlmostEqual(s, 2 / 3)


if __name__ == "__main__":
    unittest.main()
