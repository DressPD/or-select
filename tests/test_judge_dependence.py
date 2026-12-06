"""Checks of the linear programs for Copeland's accuracy over every dependence between comparisons (N up to 5)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import judge_profiles as jp  # noqa: E402

try:
    import judge_dependence as jd  # noqa: E402
except ImportError:  # scipy is an optional dependency of this script
    jd = None


@unittest.skipIf(jd is None, "scipy not installed")
class DependenceBoundTests(unittest.TestCase):
    def test_three_candidates_match_the_closed_forms(self):
        for q in (0.55, 0.7, 0.8, 0.95):
            lo, hi = jd.extremes(3, 1, q)
            self.assertAlmostEqual(lo, max(0.0, 2 * q - 1), places=9)
            self.assertAlmostEqual(hi, q, places=9)
            lo, hi = jd.extremes(3, 2, q)
            self.assertAlmostEqual(lo, q, places=9)
            self.assertAlmostEqual(hi, 1.0, places=9)

    def test_independent_comparisons_lie_between_the_extremes(self):
        for n in (4, 5):
            for k in range(1, n):
                for q in (0.55, 0.7, 0.9):
                    lo, hi = jd.extremes(n, k, q)
                    value = jp._cop_k(n, k, q)
                    self.assertLessEqual(lo - 1e-9, value)
                    self.assertLessEqual(value, hi + 1e-9)

    def test_minimum_is_nondecreasing_in_q_and_exact_at_the_ends(self):
        for n, k in ((4, 1), (4, 2), (5, 2)):
            previous = -1.0
            for q in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
                lo, hi = jd.extremes(n, k, q)
                self.assertGreaterEqual(lo, previous - 1e-9)
                previous = lo
            self.assertAlmostEqual(jd.extremes(n, k, 1.0)[0], 1.0, places=9)

    def test_fair_coins_make_every_dependence_equivalent_in_expectation_bounds(self):
        # at q = 1/2 every pair is a fair coin; the independent value (= k/n by symmetry) must sit inside the extremes
        for n in (4, 5):
            for k in range(1, n):
                lo, hi = jd.extremes(n, k, 0.5)
                self.assertLessEqual(lo - 1e-9, k / n)
                self.assertLessEqual(k / n, hi + 1e-9)
                self.assertAlmostEqual(jp._cop_k(n, k, 0.5), k / n, places=9)

    def test_interpolated_grid_is_accurate_for_four_candidates(self):
        grid = jd.Grid(4, points=41)
        for k in (1, 2, 3):
            for q in (0.53, 0.77, 0.91):
                self.assertAlmostEqual(grid.a_min(k, q), jd.extremes(4, k, q)[0], places=3)


if __name__ == "__main__":
    unittest.main()
