"""Checks of the profile break-even and of the judge-dependence extremes against independent computations."""
import math
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import judge_profiles as jp  # noqa: E402
import stat_robustness as sr  # noqa: E402


class FrechetExtremes(unittest.TestCase):
    def test_k1_extremes_are_2q_minus_1_and_q(self):
        for q in (Fraction(1, 2), Fraction(3, 5), Fraction(7, 10), Fraction(4, 5), Fraction(19, 20), Fraction(1)):
            lo, hi = jp.frechet_extremes((1, 0, 0), q)
            self.assertEqual((lo, hi), (2 * q - 1, q))

    def test_k2_extremes_are_q_and_1(self):
        for q in (Fraction(1, 2), Fraction(3, 5), Fraction(7, 10), Fraction(4, 5), Fraction(19, 20), Fraction(1)):
            lo, hi = jp.frechet_extremes((1, 1, 0), q)
            self.assertEqual((lo, hi), (q, Fraction(1)))

    def test_independent_comparisons_lie_inside_the_extremes(self):
        for q in (0.55, 0.7, 0.9):
            a1 = jp.copeland_correct_prob((1, 0, 0), q)
            a2 = jp.copeland_correct_prob((1, 1, 0), q)
            self.assertTrue(jp.robust_a_min(1, q) - 1e-12 <= a1 <= jp.robust_a_max(1, q) + 1e-12)
            self.assertTrue(jp.robust_a_min(2, q) - 1e-12 <= a2 <= jp.robust_a_max(2, q) + 1e-12)

    def test_random_couplings_respect_the_extremes(self):
        # build random joint laws of the three comparisons with the right marginals by mixing the vertices' neighbourhood:
        # a random law is projected by iterative proportional fitting, then its accuracy must lie within the extremes
        rng = random.Random(2)
        pairs = [(0, 1), (0, 2), (1, 2)]
        eps = (1, 0, 0)
        q = 0.7
        marg = [(q if eps[i] else 1 - q) if eps[i] != eps[j] else 0.5 for i, j in pairs]
        outcomes = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
        for _ in range(30):
            w = [rng.random() + 0.05 for _ in outcomes]
            for _ in range(500):  # iterative proportional fitting to the three marginals
                for t in range(3):
                    s1 = sum(x for x, o in zip(w, outcomes) if o[t] == 1) / sum(w)
                    w = [x * (marg[t] / s1 if o[t] == 1 else (1 - marg[t]) / (1 - s1)) for x, o in zip(w, outcomes)]
                z = sum(w)
                w = [x / z for x in w]
            acc = 0.0
            for x, o in zip(w, outcomes):
                wins = [0, 0, 0]
                for (i, j), r in zip(pairs, o):
                    wins[i if r else j] += 1
                best = max(wins)
                win = [i for i in range(3) if wins[i] == best]
                acc += x * sum(eps[i] for i in win) / len(win)
            self.assertTrue(2 * q - 1 - 1e-9 <= acc <= q + 1e-9)


def accuracy_from_joint(eps, joint):
    """Copeland's exact correct-selection probability for a given joint law over (pair01, pair02, pair12) outcomes,
    where 1 means the first candidate of the pair wins; ties are broken uniformly over candidates."""
    pairs = [(0, 1), (0, 2), (1, 2)]
    total = Fraction(0)
    for outcome, prob in joint.items():
        wins = [0, 0, 0]
        for (i, j), x in zip(pairs, outcome):
            wins[i if x else j] += 1
        best = max(wins)
        winners = [i for i in range(3) if wins[i] == best]
        total += Fraction(prob) * Fraction(sum(eps[i] for i in winners), len(winners))
    return total


class ExplicitCouplings(unittest.TestCase):
    """The constructions used in the proof of Proposition 4.4, built by hand."""

    def test_k1_lower_end(self):
        for q in (Fraction(3, 5), Fraction(3, 4), Fraction(9, 10)):
            h = q - Fraction(1, 2)
            # outcome = (c beats w1, c beats w2, w1 beats w2) = (X1, X2, Y); pairs of eps=(1,0,0) are (c,w1), (c,w2), (w1,w2)
            joint = {(1, 1, 1): h, (1, 1, 0): h, (1, 0, 0): 1 - q, (0, 1, 1): 1 - q}
            self.assertEqual(sum(joint.values()), 1)
            self.assertEqual(sum(p for o, p in joint.items() if o[0]), q)  # X1 marginal
            self.assertEqual(sum(p for o, p in joint.items() if o[1]), q)  # X2 marginal
            self.assertEqual(sum(p for o, p in joint.items() if o[2]), Fraction(1, 2))  # Y marginal
            self.assertEqual(accuracy_from_joint((1, 0, 0), joint), 2 * q - 1)

    def test_k1_upper_end(self):
        for q in (Fraction(3, 5), Fraction(3, 4), Fraction(9, 10)):
            joint = {(1, 1, 1): q / 2, (1, 1, 0): q / 2, (0, 0, 1): (1 - q) / 2, (0, 0, 0): (1 - q) / 2}
            self.assertEqual(accuracy_from_joint((1, 0, 0), joint), q)

    def test_k2_upper_end(self):
        for q in (Fraction(3, 5), Fraction(3, 4), Fraction(9, 10)):
            h = q - Fraction(1, 2)
            # eps=(1,1,0): pairs (c1,c2), (c1,w), (c2,w); outcome = (Z, X1, X2)
            joint = {(1, 1, 1): h, (0, 1, 1): h, (1, 1, 0): 1 - q, (0, 0, 1): 1 - q}
            self.assertEqual(sum(joint.values()), 1)
            self.assertEqual(sum(p for o, p in joint.items() if o[0]), Fraction(1, 2))  # Z marginal
            self.assertEqual(sum(p for o, p in joint.items() if o[1]), q)  # X1 marginal
            self.assertEqual(sum(p for o, p in joint.items() if o[2]), q)  # X2 marginal
            self.assertEqual(accuracy_from_joint((1, 1, 0), joint), 1)

    def test_k2_lower_end(self):
        for q in (Fraction(3, 5), Fraction(3, 4), Fraction(9, 10)):
            joint = {(1, 1, 1): q / 2, (0, 1, 1): q / 2, (1, 0, 0): (1 - q) / 2, (0, 0, 0): (1 - q) / 2}
            self.assertEqual(accuracy_from_joint((1, 1, 0), joint), q)


class ProfileBreakEven(unittest.TestCase):
    def test_profile_of_stored_style_answers(self):
        self.assertEqual(jp.profile(["A", "A", "C"], [1, 1, 0]), (2, (1,)))
        self.assertEqual(jp.profile(["A", "B", "B"], [0, 1, 0]), (1, (1, 1)))
        self.assertEqual(jp.profile(["B", "B", "A"], [0, 0, 1]), (1, (2,)))
        self.assertEqual(jp.profile([None, None, "A"], [0, 0, 1]), (1, (1, 1)))  # unextractable answers never repeat

    def test_collided_wrong_answers_make_plurality_wrong(self):
        self.assertAlmostEqual(jp.gap((1, (2,)), 0.7), jp.copeland_correct_prob((1, 0, 0), 0.7))
        self.assertAlmostEqual(jp.gap((1, (1, 1)), 0.7), jp.copeland_correct_prob((1, 0, 0), 0.7) - 1 / 3)

    def test_distinct_wrong_answers_recover_the_ratio_rule(self):
        counts = {(1, (1, 1)): 32, (2, (1,)): 42, (3, ()): 400, (0, (1, 1, 1)): 58}
        self.assertAlmostEqual(jp.break_even(counts), sr.q_from_ratio(42 / 32), places=7)

    def test_stored_pool_counts(self):
        counts = {(0, (1, 1, 1)): 7, (0, (2, 1)): 12, (0, (3,)): 30, (1, (1, 1)): 12, (1, (2,)): 20, (2, (1,)): 42, (3, ()): 409}
        self.assertAlmostEqual(jp.break_even(counts), 0.6, places=6)  # the mean gap is exactly zero at q = 0.6
        rob = jp.break_even(counts, jp.robust_gap_min)
        self.assertAlmostEqual(rob, 0.7358, places=3)
        self.assertGreater(rob, jp.break_even(counts))

    def test_closed_form_worst_case_threshold_for_distinct_wrong_answers(self):
        n1, n2 = 32, 42
        counts = {(1, (1, 1)): n1, (2, (1,)): n2, (3, ()): 458}
        closed = (4 * n1 + 3 * n2) / (3 * (2 * n1 + n2))
        self.assertAlmostEqual(jp.break_even(counts, jp.robust_gap_min), closed, places=7)

    def test_best_case_never_loses(self):
        counts = {(1, (1, 1)): 32, (1, (2,)): 20, (2, (1,)): 42, (3, ()): 409, (0, (3,)): 30}
        for q in (0.5, 0.6, 0.8):
            self.assertGreaterEqual(jp.mean_gap(counts, q, jp.robust_gap_max), -1e-12)

    def test_gap_is_nondecreasing_in_q(self):
        for prof in ((1, (1, 1)), (1, (2,)), (2, (1,)), (0, (3,))):
            vals = [jp.gap(prof, 0.5 + 0.05 * i) for i in range(11)]
            self.assertTrue(all(b >= a - 1e-12 for a, b in zip(vals, vals[1:])), prof)


class ZEstimator(unittest.TestCase):
    def test_degenerate_samples_give_nan_not_an_exception(self):
        self.assertTrue(math.isnan(jp.z_se({(3, ()): 40}, 0.5)))  # nothing for a judge to improve: root on the boundary
        self.assertTrue(math.isnan(jp.z_se({}, 0.7)))
        counts = {(3, ()): 40, (2, (1,)): 3}  # no problem with one correct candidate: the break-even is at the boundary
        self.assertTrue(math.isnan(jp.z_se(counts, jp.break_even(counts))))

    def test_matches_the_ratio_delta_method_for_distinct_wrong_answers(self):
        n1, n2, n = 32, 42, 532
        counts = {(1, (1, 1)): n1, (2, (1,)): n2, (3, ()): n - n1 - n2}
        q_star = jp.break_even(counts)
        self.assertAlmostEqual(jp.z_se(counts, q_star), sr.qstar_delta_se(n1, n2, n), places=5)

    def test_simulated_spread_matches_the_formula(self):
        rng = random.Random(4)
        types = [(0, (3,)), (0, (2, 1)), (1, (1, 1)), (1, (2,)), (2, (1,)), (3, ())]
        probs = [30, 19, 12, 20, 42, 409]
        n = sum(probs)
        base = {t: c for t, c in zip(types, probs)}
        q0 = jp.break_even(base)
        se = jp.z_se(base, q0)
        draws = []
        for _ in range(600):
            sample: dict = {}
            for _ in range(n):
                t = rng.choices(types, weights=probs)[0]
                sample[t] = sample.get(t, 0) + 1
            draws.append(jp.break_even(sample))
        mean = sum(draws) / len(draws)
        sd = math.sqrt(sum((d - mean) ** 2 for d in draws) / (len(draws) - 1))
        self.assertLess(abs(sd - se) / se, 0.15)


if __name__ == "__main__":
    unittest.main()
