"""Checks of two statements corrected after review: the value of one comparison, and the break-even interval."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stat_robustness as sr  # noqa: E402


def value_of_comparison(pi, q):
    """Brute force over the joint law of (state, verdict).

    States 1 and 2 are the two most probable classes, state 0 is 'none correct' and states 3.. are other classes.
    A mixed comparison names the correct class with probability q; otherwise the verdict is a fair coin.
    Returns (optimal accuracy after the verdict, accuracy of following the verdict, accuracy without it).
    """
    joint = {1: {}, 2: {}}
    for state, mass in enumerate(pi):
        p_names_1 = q if state == 1 else (1 - q if state == 2 else 0.5)
        joint[1][state] = mass * p_names_1
        joint[2][state] = mass * (1 - p_names_1)
    optimal = sum(max(joint[v][s] for s in (1, 2, *range(3, len(pi)))) for v in (1, 2))
    follow = joint[1][1] + joint[2][2]
    return optimal, follow, max(pi[1:])


class GateValueTests(unittest.TestCase):
    def test_optimal_use_gains_the_positive_part_only(self):
        rng = random.Random(7)
        for _ in range(400):
            k = rng.randint(3, 6)
            masses = sorted((rng.random() for _ in range(k)), reverse=True)
            total = sum(masses)
            ranked = [m / total for m in masses]
            pi = [0.0] + ranked  # state 0 (no class correct) carries no mass; classes follow in decreasing order
            q = rng.uniform(0.5, 1.0)
            optimal, follow, none = value_of_comparison(pi, q)
            pi1, pi2 = pi[1], pi[2]
            self.assertAlmostEqual(optimal - none, max(q * pi2 - (1 - q) * pi1, 0.0), places=12)
            self.assertAlmostEqual(follow - none, q * pi2 - (1 - q) * pi1, places=12)

    def test_following_the_verdict_can_lose(self):
        optimal, follow, none = value_of_comparison([0.0, 0.8, 0.2], 0.6)
        self.assertLess(follow, none)
        self.assertAlmostEqual(optimal, none, places=12)


class BreakEvenIntervalTests(unittest.TestCase):
    def test_positive_second_moment_whenever_the_first_is_positive(self):
        rng = random.Random(3)
        for _ in range(200):
            support = [rng.choice([0.0, 1.0, rng.random()]) for _ in range(rng.randint(1, 5))]
            weights = [rng.random() for _ in support]
            total = sum(weights)
            m1 = sum(w / total * p * (1 - p) ** 2 for w, p in zip(weights, support))
            m2 = sum(w / total * p**2 * (1 - p) for w, p in zip(weights, support))
            if m1 > 1e-15:
                self.assertGreater(m2, 0.0)
                q = sr.q_from_ratio(m2 / m1)
                self.assertGreater(q, 0.5)
                self.assertLess(q, 1.0)


if __name__ == "__main__":
    unittest.main()
