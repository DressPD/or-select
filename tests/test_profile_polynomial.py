"""The polynomial form of Copeland's accuracy and the break-even for pools of more than three candidates."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import judge_profiles as jp  # noqa: E402


class PolynomialTests(unittest.TestCase):
    def test_polynomial_equals_direct_enumeration(self):
        for n in (3, 4, 5):
            for k in range(n + 1):
                for q in (0.5, 0.63, 0.8, 1.0):
                    direct = jp.copeland_correct_prob(tuple([1] * k + [0] * (n - k)), q)
                    self.assertAlmostEqual(jp._cop_k(n, k, q), direct, places=12)

    def test_boundary_values(self):
        for n in (3, 6):
            self.assertAlmostEqual(jp._cop_k(n, 0, 0.7), 0.0, places=12)
            self.assertAlmostEqual(jp._cop_k(n, n, 0.7), 1.0, places=12)
            for k in range(1, n):  # at q = 1 a correct candidate always has the most wins among mixed pairs
                self.assertGreater(jp._cop_k(n, k, 1.0), jp._cop_k(n, k, 0.5))

    def test_six_candidate_break_even_is_a_root_inside_the_interval(self):
        counts = {(6, ()): 300, (5, (1,)): 40, (4, (2,)): 20, (3, (1, 1, 1)): 15, (2, (4,)): 10, (1, (1, 1, 1, 1, 1)): 5,
                  (1, (5,)): 5, (0, (6,)): 7}
        q = jp.break_even(counts)
        self.assertGreater(q, 0.5)
        self.assertLess(q, 1.0)
        self.assertAlmostEqual(jp.mean_gap(counts, q), 0.0, places=7)
        self.assertLess(jp.mean_gap(counts, q - 0.01), 0.0)


if __name__ == "__main__":
    unittest.main()
