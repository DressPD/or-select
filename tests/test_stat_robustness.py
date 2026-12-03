import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stat_robustness as sr  # noqa: E402


def delta(p: float, q: float) -> float:
    """Theorem 1: Copeland minus plurality accuracy, N = 3."""
    return p * (1 - p) * ((1 - p) * (2 * q - 1) * (q + 1) - p * (3 - 2 * q) * (1 - q))


class StatRobustnessTests(unittest.TestCase):
    def test_exact_and_mid_p(self):
        self.assertAlmostEqual(sr.mcnemar_exact(10, 13), 0.6776, places=3)
        self.assertLess(sr.mcnemar_exact(10, 32), 0.001)
        self.assertLessEqual(sr.mcnemar_midp(3, 9), sr.mcnemar_exact(3, 9))
        self.assertIsNone(sr.mcnemar_exact(0, 0))

    def test_holm(self):
        adj = sr.holm([0.01, 0.04, 0.03, None])
        self.assertAlmostEqual(adj[0], 0.03)
        self.assertAlmostEqual(adj[2], 0.06)
        self.assertAlmostEqual(adj[1], 0.06)
        self.assertIsNone(adj[3])

    def test_single_p_threshold_is_the_point_mass_case(self):
        for p in (0.3, 0.5, 0.8, 0.9):
            q = sr.q_from_ratio(p / (1 - p))
            self.assertAlmostEqual(q, sr.q_star(p), places=9)
            self.assertAlmostEqual(delta(p, q), 0.0, places=9)

    def test_beta_ratio_matches_quadrature(self):
        # Corollary: for p ~ Beta(a, b), E[p^2(1-p)] / E[p(1-p)^2] = (a+1)/(b+1)
        for a, b in ((0.5, 0.1), (2.0, 1.0), (4.2, 0.8)):
            n = 200000
            m1 = m2 = 0.0
            for i in range(n):
                x = (i + 0.5) / n
                w = x ** (a - 1) * (1 - x) ** (b - 1)
                m1 += w * x * (1 - x) ** 2
                m2 += w * x * x * (1 - x)
            self.assertAlmostEqual(m2 / m1, (a + 1) / (b + 1), places=2)

    def test_icc_parametrisation(self):
        pbar, rho = 0.84, 0.63
        kappa = (1 - rho) / rho
        alpha, beta = kappa * pbar, kappa * (1 - pbar)
        self.assertAlmostEqual(1 / (alpha + beta + 1), rho, places=12)
        closed = ((1 - rho) * pbar + rho) / ((1 - rho) * (1 - pbar) + rho)
        self.assertAlmostEqual(closed, (alpha + 1) / (beta + 1), places=12)

    def test_plug_in_threshold_zeroes_the_empirical_gap(self):
        counts = {1: 32, 2: 42}
        q = sr.q_from_ratio(counts[2] / counts[1])
        a, b = (2 * q - 1) * (q + 1), (3 - 2 * q) * (1 - q)
        self.assertAlmostEqual(counts[1] * a - counts[2] * b, 0.0, places=9)

    def test_power_and_mde_are_consistent(self):
        self.assertAlmostEqual(sr.power_exact_mcnemar(30, 0.5), 0.0, delta=0.06)  # size under the null
        self.assertGreater(sr.power_exact_mcnemar(60, 0.8), 0.8)
        d = sr.mde_pp(500, 40)
        self.assertIsNotNone(d)
        self.assertLessEqual(d, 8.0)

    def test_percentile_interval(self):
        rng = random.Random(1)
        vals = [rng.gauss(0, 1) for _ in range(20000)]
        lo, hi = sr.pct_ci(vals, 0.025, 0.975)
        self.assertAlmostEqual(lo, -1.96, delta=0.1)
        self.assertAlmostEqual(hi, 1.96, delta=0.1)
        self.assertTrue(math.isfinite(sr.chi2_sf_df3(7.8)))
        self.assertAlmostEqual(sr.chi2_sf_df3(7.815), 0.05, delta=0.002)


if __name__ == "__main__":
    unittest.main()
