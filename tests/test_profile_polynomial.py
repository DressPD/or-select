"""The polynomial form of Copeland's accuracy and the break-even for pools of more than three candidates."""
import itertools
import random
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


def brute_force_gap(answers, q, correct="C"):
    """Copeland minus plurality accuracy for one answer vector, computed from the answers only (no profile, no labels):
    a pair is mixed when exactly one of its answers is the correct one; every other pair is a fair coin."""
    n = len(answers)
    pairs = list(itertools.combinations(range(n), 2))
    cop = 0.0
    for outcome in itertools.product((0, 1), repeat=len(pairs)):
        prob, wins = 1.0, [0] * n
        for (i, j), o in zip(pairs, outcome):
            ci, cj = answers[i] == correct, answers[j] == correct
            p_first = (q if ci else 1 - q) if ci != cj else 0.5
            prob *= p_first if o else 1 - p_first
            wins[i if o else j] += 1
        winners = [i for i in range(n) if wins[i] == max(wins)]
        cop += prob * sum(answers[i] == correct for i in winners) / len(winners)
    classes = {a: answers.count(a) for a in set(answers)}
    leaders = [a for a, k in classes.items() if k == max(classes.values())]
    return cop - (1 / len(leaders) if correct in leaders else 0.0)


class ProfileClaimTests(unittest.TestCase):
    def test_gap_is_an_average_of_a_function_of_the_profile_under_any_dependence(self):
        # Proposition (any wrong-answer pattern): Delta = E g_R(q) for every joint law of the answers. Strongly dependent random
        # laws over all 4^4 answer vectors; the profile-level value must equal the answer-level brute force, vector by vector.
        rng = random.Random(11)
        for q in (0.55, 0.7, 0.9):
            weights = {v: rng.random() ** 4 for v in itertools.product("Cabd", repeat=4)}
            total = sum(weights.values())
            direct = sum(w / total * brute_force_gap(v, q) for v, w in weights.items())
            via_profiles = 0.0
            for v, w in weights.items():
                eps = [a == "C" for a in v]
                via_profiles += w / total * jp.gap(jp.profile(list(v), eps), q)
            self.assertAlmostEqual(direct, via_profiles, places=10)


if __name__ == "__main__":
    unittest.main()
