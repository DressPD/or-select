"""Independent checks of the break-even propositions (no use of the closed forms inside the enumeration)."""
import itertools
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stat_robustness as sr  # noqa: E402


def accuracies_given_labels(eps, q):
    """Exact (plurality, Copeland) accuracy for N=3 given the correctness vector, by enumerating the three comparisons.
    Correct candidates share one answer, wrong answers are distinct; a mixed pair favors the correct candidate with
    probability q, a same-class pair is a fair coin; all ties are broken uniformly."""
    answers = ["C" if e else f"w{i}" for i, e in enumerate(eps)]
    counts = {a: answers.count(a) for a in answers}
    top = max(counts.values())
    leaders = [a for a in counts if counts[a] == top]
    plurality = sum(1 for a in leaders if a == "C") / len(leaders)
    pairs = [(0, 1), (0, 2), (1, 2)]
    cop = 0.0
    for outcome in itertools.product((0, 1), repeat=3):  # 1: first candidate of the pair wins
        prob, wins = 1.0, [0, 0, 0]
        for (i, j), o in zip(pairs, outcome):
            if eps[i] != eps[j]:
                p_first = q if eps[i] else 1 - q  # the correct candidate wins with probability q
            else:
                p_first = 0.5
            prob *= p_first if o else 1 - p_first
            wins[i if o else j] += 1
        best = max(wins)
        winners = [i for i in range(3) if wins[i] == best]
        cop += prob * sum(eps[i] for i in winners) / len(winners)
    return plurality, cop


def gap_for_joint(joint, q):
    return sum(w * (lambda a: a[1] - a[0])(accuracies_given_labels(e, q)) for e, w in joint.items())


class BreakEvenTheory(unittest.TestCase):
    def test_gap_depends_on_dependence_only_through_k(self):
        rng = random.Random(7)
        for _ in range(40):
            # arbitrary, strongly dependent joint laws over {0,1}^3, including negative dependence
            w = [rng.random() ** 3 for _ in range(8)]
            z = sum(w)
            joint = {e: x / z for e, x in zip(itertools.product((0, 1), repeat=3), w)}
            q = rng.uniform(0.5, 1.0)
            pi = [sum(v for e, v in joint.items() if sum(e) == k) for k in range(4)]
            a, b = (2 * q - 1) * (q + 1), (3 - 2 * q) * (1 - q)
            self.assertAlmostEqual(gap_for_joint(joint, q), (pi[1] * a - pi[2] * b) / 3, places=12)

    def test_root_is_the_break_even_under_dependence(self):
        joint = {(0, 0, 0): 0.1, (1, 0, 0): 0.12, (0, 1, 0): 0.08, (0, 0, 1): 0.05, (1, 1, 0): 0.2, (1, 0, 1): 0.05, (0, 1, 1): 0.1, (1, 1, 1): 0.3}
        pi = [sum(v for e, v in joint.items() if sum(e) == k) for k in range(4)]
        q = sr.q_from_ratio(pi[2] / pi[1])
        self.assertAlmostEqual(gap_for_joint(joint, q), 0.0, places=10)
        self.assertLess(gap_for_joint(joint, q - 0.02), 0)
        self.assertGreater(gap_for_joint(joint, q + 0.02), 0)

    def test_independent_case_recovers_theorem_one(self):
        p, q = 0.8, 0.9
        joint = {e: math.prod(p if x else 1 - p for x in e) for e in itertools.product((0, 1), repeat=3)}
        delta = p * (1 - p) * ((1 - p) * (2 * q - 1) * (q + 1) - p * (3 - 2 * q) * (1 - q))
        self.assertAlmostEqual(gap_for_joint(joint, q), delta, places=12)

    def test_h_prime_matches_finite_difference(self):
        h = lambda q: (2 * q - 1) * (q + 1) / ((3 - 2 * q) * (1 - q))  # noqa: E731
        for q in (0.55, 0.69, 0.9):
            eps = 1e-6
            self.assertAlmostEqual(sr.h_prime(q), (h(q + eps) - h(q - eps)) / (2 * eps), places=4)

    def test_delta_method_variance_matches_simulation(self):
        n, pis = 532, (0.092, 0.0602, 0.0789, 0.769)  # shares of problems with k = 0, 1, 2, 3 correct
        rng = random.Random(11)
        draws = []
        for _ in range(3000):
            counts = [0, 0, 0, 0]
            for u in (rng.random() for _ in range(n)):
                counts[0 if u < pis[0] else 1 if u < pis[0] + pis[1] else 2 if u < sum(pis[:3]) else 3] += 1
            if counts[1]:
                draws.append(sr.q_from_ratio(counts[2] / counts[1]))
        mean = sum(draws) / len(draws)
        sd = math.sqrt(sum((d - mean) ** 2 for d in draws) / (len(draws) - 1))
        n1, n2 = round(pis[1] * n), round(pis[2] * n)
        se = sr.qstar_delta_se(n1, n2, n)
        self.assertLess(abs(sd - se) / se, 0.12)


if __name__ == "__main__":
    unittest.main()
