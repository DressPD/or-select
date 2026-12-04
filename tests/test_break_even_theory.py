"""Independent checks of the break-even propositions (no use of the closed forms inside the enumeration)."""
import itertools
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stat_robustness as sr  # noqa: E402


def _copeland(eps, q, pool):
    """Exact probability that the Copeland winner among the candidates in `pool` is correct, by enumerating every comparison
    outcome among them. A mixed pair favors the correct candidate with probability q, a same-class pair is a fair coin,
    ties are broken uniformly."""
    pairs = list(itertools.combinations(pool, 2))
    total = 0.0
    for outcome in itertools.product((0, 1), repeat=len(pairs)):  # 1: first candidate of the pair wins
        prob, wins = 1.0, {i: 0 for i in pool}
        for (i, j), o in zip(pairs, outcome):
            p_first = (q if eps[i] else 1 - q) if eps[i] != eps[j] else 0.5
            prob *= p_first if o else 1 - p_first
            wins[i if o else j] += 1
        best = max(wins.values())
        winners = [i for i in pool if wins[i] == best]
        total += prob * sum(eps[i] for i in winners) / len(winners)
    return total


def accuracies_given_labels(eps, q):
    """Exact (plurality, Copeland) accuracy for any N given the correctness vector. Correct candidates share one answer,
    wrong answers are distinct."""
    n = len(eps)
    answers = ["C" if e else f"w{i}" for i, e in enumerate(eps)]
    counts = {a: answers.count(a) for a in answers}
    top = max(counts.values())
    leaders = [a for a in counts if counts[a] == top]
    plurality = sum(1 for a in leaders if a == "C") / len(leaders)
    return plurality, _copeland(eps, q, list(range(n)))


def rule_h_given_labels(eps, q):
    """Rule H: the most-voted answer; if several answers tie, Copeland among the tied candidates only."""
    answers = ["C" if e else f"w{i}" for i, e in enumerate(eps)]
    counts = {a: answers.count(a) for a in answers}
    top = max(counts.values())
    leaders = [a for a in counts if counts[a] == top]
    if len(leaders) == 1:
        return 1.0 if leaders[0] == "C" else 0.0
    pool = [i for i, a in enumerate(answers) if a in leaders]
    return _copeland(eps, q, pool)


def random_joint(n, rng):
    w = [rng.random() ** 3 for _ in range(2**n)]
    z = sum(w)
    return {e: x / z for e, x in zip(itertools.product((0, 1), repeat=n), w)}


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


class GeneralN(unittest.TestCase):
    """Checks of the claims behind extending Proposition 4.1 beyond N = 3."""

    def canonical(self, n, k, q):
        eps = tuple([1] * k + [0] * (n - k))
        return accuracies_given_labels(eps, q)

    def test_gap_depends_on_dependence_only_through_k_for_n_4_and_5(self):
        rng = random.Random(3)
        for n in (4, 5):
            for _ in range(6):
                joint = random_joint(n, rng)
                q = rng.uniform(0.5, 1.0)
                pi = [sum(v for e, v in joint.items() if sum(e) == k) for k in range(n + 1)]
                brute = sum(w * (lambda a: a[1] - a[0])(accuracies_given_labels(e, q)) for e, w in joint.items())
                formula = sum(pi[k] * (lambda a: a[1] - a[0])(self.canonical(n, k, q)) for k in range(n + 1))
                self.assertAlmostEqual(brute, formula, places=12)

    def test_plurality_given_k_is_zero_one_over_n_one(self):
        for n in (3, 4, 5):
            v = [self.canonical(n, k, 0.8)[0] for k in range(n + 1)]
            self.assertAlmostEqual(v[0], 0.0)
            self.assertAlmostEqual(v[1], 1 / n)
            for k in range(2, n + 1):
                self.assertAlmostEqual(v[k], 1.0)

    def test_copeland_given_k_is_nondecreasing_in_q(self):
        grid = [0.5 + 0.05 * i for i in range(11)]
        for n in (3, 4, 5):
            for k in range(n + 1):
                acc = [self.canonical(n, k, q)[1] for q in grid]
                self.assertTrue(all(b >= a - 1e-12 for a, b in zip(acc, acc[1:])), (n, k))

    def test_rule_h_dominates_both_under_any_dependence(self):
        rng = random.Random(5)
        for n in (3, 4):
            for _ in range(8):
                joint = random_joint(n, rng)
                q = rng.uniform(0.5, 1.0)
                h = sum(w * rule_h_given_labels(e, q) for e, w in joint.items())
                pl = sum(w * accuracies_given_labels(e, q)[0] for e, w in joint.items())
                cop = sum(w * accuracies_given_labels(e, q)[1] for e, w in joint.items())
                self.assertGreaterEqual(h, pl - 1e-12)
                self.assertGreaterEqual(h, cop - 1e-12)

    def test_optimality_needs_exchangeable_candidates(self):
        # the lone correct candidate is almost always c0: ignoring the judge and taking c0 beats Rule H
        joint = {(1, 0, 0): 0.9, (0, 1, 0): 0.1}
        q = 0.55
        h = sum(w * rule_h_given_labels(e, q) for e, w in joint.items())
        always_c0 = sum(w * e[0] for e, w in joint.items())
        self.assertGreater(always_c0, h + 0.05)


if __name__ == "__main__":
    unittest.main()
