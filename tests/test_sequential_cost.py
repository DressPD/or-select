"""Checks of the exact dynamic program for buying comparisons at a fee (scripts/sequential_cost.py)."""
import sys
import unittest
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import judge_profiles as jp  # noqa: E402
import sequential_cost as sc  # noqa: E402


class SequentialCostTests(unittest.TestCase):
    def test_free_comparisons_match_the_closed_form(self):
        # Proposition (vote-first): at zero fee the optimum equals P(k>=2) + N p (1-p)^(N-1) a_{N,1}(q), exactly.
        for n in (3, 4):
            for p in (0.3, 0.5, 0.8):
                for q in (0.55, 0.8, 0.95):
                    value, _ = sc.solve(n, p, q, 0.0)
                    closed = 1 - (1 - p) ** n - n * p * (1 - p) ** (n - 1) + n * p * (1 - p) ** (n - 1) * jp._cop_k(n, 1, q)
                    self.assertAlmostEqual(value, closed, places=12)

    def test_a_large_fee_buys_nothing(self):
        for n in (3, 4):
            value, calls = sc.solve(n, 0.5, 0.8, 1.0)
            self.assertEqual(calls, 0.0)
            self.assertAlmostEqual(value, sc.vote_value(n, 0.5), places=12)

    def test_optimal_dominates_both_fixed_policies_and_is_monotone_in_the_fee(self):
        n, p, q = 4, 0.5, 0.8
        previous_value, previous_calls = None, None
        for c in (0.0, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1):
            value, calls = sc.solve(n, p, q, c)
            self.assertGreaterEqual(value, sc.vote_value(n, p) - 1e-12)
            self.assertGreaterEqual(value, sc.rule_h(n, p, q, c)[0] - 1e-12)
            self.assertLessEqual(calls, comb(n, 2) * ((1 - p) ** n + n * p * (1 - p) ** (n - 1)) + 1e-12)
            if previous_value is not None:
                self.assertLessEqual(value, previous_value + 1e-12)
                self.assertLessEqual(calls, previous_calls + 1e-12)
            previous_value, previous_calls = value, calls

    def test_the_optimum_buys_n_minus_one_pairs_for_three_and_four_candidates(self):
        # observed over this grid at fee 0.01; a regression test of the statement made in the paper, not a theorem
        for n in (3, 4):
            for p in (0.3, 0.5, 0.7):
                for q in (0.7, 0.8, 0.9):
                    p_distinct = (1 - p) ** n + n * p * (1 - p) ** (n - 1)
                    _, calls = sc.solve(n, p, q, 0.01)
                    self.assertAlmostEqual(calls / p_distinct, n - 1, places=9)

    def test_rule_h_equals_voting_at_the_reported_fee(self):
        n, p, q = 3, 0.5, 0.8
        gain = n * p * (1 - p) ** (n - 1) * jp._cop_k(n, 1, q) - p * (1 - p) ** (n - 1)
        c_h = gain / (comb(n, 2) * ((1 - p) ** n + n * p * (1 - p) ** (n - 1)))
        self.assertAlmostEqual(sc.rule_h(n, p, q, c_h)[0], sc.vote_value(n, p), places=12)


if __name__ == "__main__":
    unittest.main()
