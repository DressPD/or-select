"""Answer-profile break-even and judge-dependence bounds (offline, standard library only).

Model (as in the paper, relaxed). N candidates; the correct ones share one answer; wrong answers may repeat in any pattern. The
judge's pairwise comparisons, given the labels, favor the correct candidate with probability q on a mixed pair and are fair
coins on every other pair; Copeland ties are broken uniformly over candidates, plurality ties uniformly over the tied answers.

  profile(answers, correct)   -> (k, wrong-class sizes), the only features of a problem that the gap depends on
  gap(profile, q)             -> Copeland accuracy minus plurality accuracy for a problem with that profile (independent comparisons)
  break_even(counts, fn)      -> smallest q in [1/2, 1] with mean gap >= 0 (the gap is nondecreasing in q)
  z_se(counts, q)             -> Z-estimator standard error of the plug-in break-even, sqrt(Var g / n) / |E g'|
  frechet_extremes(eps, q)    -> exact min and max of Copeland's accuracy over every coupling of the comparisons with the stated
                                 marginals, by enumerating the vertices of the coupling polytope (N = 3, exact rational arithmetic)
  robust_gap_min / _max       -> the same extremes in closed form for N = 3: a_1 in [2q-1, q], a_2 in [q, 1]
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction
from functools import lru_cache


# ----------------------------------------------------------------------------- selectors given labels
def copeland_correct_prob(eps, q, pool=None) -> float:
    """Exact probability that the Copeland winner among `pool` is correct (independent comparisons)."""
    pool = list(range(len(eps))) if pool is None else list(pool)
    pairs = list(itertools.combinations(pool, 2))
    total = 0.0
    for outcome in itertools.product((0, 1), repeat=len(pairs)):  # 1: the first candidate of the pair wins
        prob, wins = 1.0, {i: 0 for i in pool}
        for (i, j), o in zip(pairs, outcome):
            p_first = (q if eps[i] else 1 - q) if eps[i] != eps[j] else 0.5
            prob *= p_first if o else 1 - p_first
            wins[i if o else j] += 1
        best = max(wins.values())
        winners = [i for i in pool if wins[i] == best]
        total += prob * sum(eps[i] for i in winners) / len(winners)
    return total


def plurality_correct_prob(answers, eps) -> float:
    counts: dict = {}
    for a in answers:
        counts[a] = counts.get(a, 0) + 1
    top = max(counts.values())
    leaders = [a for a in counts if counts[a] == top]
    correct_answers = {a for a, e in zip(answers, eps) if e}
    return sum(1 for a in leaders if a in correct_answers) / len(leaders)


# ----------------------------------------------------------------------------- profiles
def profile(answers, correct) -> tuple:
    """(k, sorted wrong-class sizes). `answers` are hashable; None marks an unextractable answer and counts as its own class."""
    wrong = [("none", i) if a is None else a for i, (a, c) in enumerate(zip(answers, correct)) if not c]
    sizes: dict = {}
    for a in wrong:
        sizes[a] = sizes.get(a, 0) + 1
    return (sum(1 for c in correct if c), tuple(sorted(sizes.values(), reverse=True)))


def canonical(prof) -> tuple[list, list]:
    """A labelled answer vector with the given profile: correct candidates first."""
    k, sizes = prof
    answers, eps = ["C"] * k, [1] * k
    for j, s in enumerate(sizes):
        answers += [f"w{j}"] * s
        eps += [0] * s
    return answers, eps


@lru_cache(maxsize=None)
def _cop_poly(n: int, k: int) -> tuple[int, tuple[float, ...]]:
    """Copeland's correct-selection probability given k correct of n candidates, as a polynomial in q: the pair
    (m, coef) with sum_a coef[a] q^a (1-q)^(m-a), where m = k(n-k) is the number of mixed pairs and a counts those won by the
    correct candidate. Same-class pairs are fair coins and contribute 1/2 each. One enumeration serves every q."""
    eps = tuple([1] * k + [0] * (n - k))
    pairs = list(itertools.combinations(range(n), 2))
    m = k * (n - k)
    coef = [0.0] * (m + 1)
    fair = [eps[i] == eps[j] for i, j in pairs]
    weight_fair = 0.5 ** sum(fair)
    for outcome in itertools.product((0, 1), repeat=len(pairs)):  # 1: the first candidate of the pair wins
        wins, a = [0] * n, 0
        for (i, j), same, o in zip(pairs, fair, outcome):
            winner = i if o else j
            wins[winner] += 1
            if not same and eps[winner]:
                a += 1
        best = max(wins)
        winners = [i for i in range(n) if wins[i] == best]
        coef[a] += weight_fair * sum(eps[i] for i in winners) / len(winners)
    return m, tuple(coef)


def _cop_k(n: int, k: int, q: float) -> float:
    m, coef = _cop_poly(n, k)
    return sum(c * q**a * (1 - q) ** (m - a) for a, c in enumerate(coef))


def gap(prof, q: float) -> float:
    answers, eps = canonical(prof)
    return _cop_k(len(eps), prof[0], q) - plurality_correct_prob(answers, eps)


def gap_derivative(prof, q: float, h: float = 1e-6) -> float:
    return (gap(prof, min(q + h, 1.0)) - gap(prof, max(q - h, 0.5))) / (min(q + h, 1.0) - max(q - h, 0.5))


def mean_gap(counts: dict, q: float, fn=gap) -> float:
    n = sum(counts.values())
    return sum(c * fn(p, q) for p, c in counts.items()) / n


def break_even(counts: dict, fn=gap, tol: float = 1e-10) -> float:
    """Smallest q in [1/2, 1] with mean gap >= 0, by bisection (the mean gap is nondecreasing in q)."""
    if mean_gap(counts, 0.5, fn) >= 0:
        return 0.5
    lo, hi = 0.5, 1.0
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if mean_gap(counts, mid, fn) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def z_se(counts: dict, q_star: float) -> float:
    """Standard error of the plug-in break-even as a Z-estimator: the root of the mean of g_T(q); the limit variance is
    Var(g_T(q*)) / (E g_T'(q*))^2 and the standard error divides its square root by sqrt(n)."""
    n = sum(counts.values())
    if n == 0 or q_star <= 0.5 + 1e-9 or q_star >= 1 - 1e-9:  # the root sits on the boundary: no asymptotic interval
        return float("nan")
    mean = sum(c * gap(p, q_star) for p, c in counts.items()) / n
    var = sum(c * (gap(p, q_star) - mean) ** 2 for p, c in counts.items()) / n
    slope = sum(c * gap_derivative(p, q_star) for p, c in counts.items()) / n
    if abs(slope) < 1e-12:
        return float("nan")
    return math.sqrt(var / n) / abs(slope)


# ----------------------------------------------------------------------------- dependence between judge errors
def robust_a_min(k: int, q: float, n: int = 3) -> float:
    """Closed-form minimum over couplings of Copeland's accuracy given k correct candidates (N = 3)."""
    assert n == 3
    return {0: 0.0, 1: max(0.0, 2 * q - 1), 2: q, 3: 1.0}[k]


def robust_a_max(k: int, q: float, n: int = 3) -> float:
    assert n == 3
    return {0: 0.0, 1: q, 2: 1.0, 3: 1.0}[k]


def robust_gap_min(prof, q: float) -> float:
    answers, eps = canonical(prof)
    return robust_a_min(prof[0], q) - plurality_correct_prob(answers, eps)


def robust_gap_max(prof, q: float) -> float:
    answers, eps = canonical(prof)
    return robust_a_max(prof[0], q) - plurality_correct_prob(answers, eps)


def _solve(matrix, rhs):
    """Gaussian elimination over Fractions; returns the unique solution or None if singular."""
    n = len(matrix)
    a = [row[:] + [r] for row, r in zip(matrix, rhs)]
    for c in range(n):
        piv = next((r for r in range(c, n) if a[r][c] != 0), None)
        if piv is None:
            return None
        a[c], a[piv] = a[piv], a[c]
        a[c] = [x / a[c][c] for x in a[c]]
        for r in range(n):
            if r != c and a[r][c] != 0:
                f = a[r][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    return [a[r][n] for r in range(n)]


def frechet_extremes(eps, q: Fraction) -> tuple[Fraction, Fraction]:
    """Exact minimum and maximum of Copeland's correct-selection probability over all joint laws of the three comparisons with the
    stated marginals (N = 3). The set of couplings is a polytope; a linear objective attains its extremes at vertices, which are
    the basic feasible solutions with at most four nonzero entries."""
    assert len(eps) == 3
    q = Fraction(q)
    pairs = list(itertools.combinations(range(3), 2))
    marg = [(q if eps[i] else 1 - q) if eps[i] != eps[j] else Fraction(1, 2) for i, j in pairs]
    outcomes = list(itertools.product((0, 1), repeat=3))
    value = []
    for o in outcomes:
        wins = [0, 0, 0]
        for (i, j), x in zip(pairs, o):
            wins[i if x else j] += 1
        best = max(wins)
        winners = [i for i in range(3) if wins[i] == best]
        value.append(Fraction(sum(eps[i] for i in winners), len(winners)))
    rows = [[Fraction(o[t]) for o in outcomes] for t in range(3)] + [[Fraction(1)] * 8]
    rhs = marg + [Fraction(1)]
    best_lo, best_hi = None, None
    for basis in itertools.combinations(range(8), 4):
        sol = _solve([[rows[r][c] for c in basis] for r in range(4)], rhs)
        if sol is None or any(x < 0 for x in sol):
            continue
        v = sum(x * value[c] for x, c in zip(sol, basis))
        best_lo = v if best_lo is None or v < best_lo else best_lo
        best_hi = v if best_hi is None or v > best_hi else best_hi
    return best_lo, best_hi
