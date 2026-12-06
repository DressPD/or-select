"""Exact worst and best case of Copeland's accuracy over every dependence between judge comparisons, for N candidates.

Given which candidates are correct (k of N), the comparisons are binary variables with fixed marginals: a mixed pair favors the
correct candidate with probability q and every other pair is a fair coin. Nothing is assumed about their joint law. Copeland's
accuracy is linear in the joint law, so its minimum and maximum over all joint laws with these marginals are linear programs over
the 2^C(N,2) outcome vectors (64 for N=4, 1024 for N=5, 32768 for N=6). For N = 3 they equal 2q-1 and q (k = 1) and q and 1
(k = 2), the closed forms of Proposition "dependence between judge errors".

The minimum is nondecreasing in q: from a coupling at q, flip each wrong-winner mixed outcome to the correct winner with
probability (q'-q)/(1-q); marginals become q', and by the monotone coupling lemma Copeland's accuracy cannot fall. The
worst-case break-even therefore solves, by bisection, mean_r [a_min(N,k_r,q) - plurality_r] = 0.

    python3 scripts/judge_dependence.py        # writes outputs/judge_dependence.json and manuscript/Dependence_data.tex
"""

from __future__ import annotations

import itertools
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_profiles as jp  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=None)
def _structure(n: int, k: int):
    """For every outcome vector: the Copeland correct share, and for every pair whether the first candidate wins."""
    eps = tuple([1] * k + [0] * (n - k))
    pairs = list(itertools.combinations(range(n), 2))
    shares, first_wins = [], []
    for outcome in itertools.product((0, 1), repeat=len(pairs)):
        wins = [0] * n
        for (i, j), o in zip(pairs, outcome):
            wins[i if o else j] += 1
        best = max(wins)
        winners = [i for i in range(n) if wins[i] == best]
        shares.append(sum(eps[i] for i in winners) / len(winners))
        first_wins.append(outcome)
    return eps, pairs, shares, first_wins


def extremes(n: int, k: int, q: float) -> tuple[float, float]:
    """(minimum, maximum) of Copeland's correct-selection probability over every joint law of the comparisons."""
    if k in (0, n):
        return float(k == n), float(k == n)
    eps, pairs, shares, outcomes = _structure(n, k)
    a_eq = np.ones((len(pairs) + 1, len(outcomes)))
    b_eq = np.ones(len(pairs) + 1)
    first_wins = np.array(outcomes, dtype=float)  # outcome vectors x pairs: 1 when the first candidate of the pair wins
    for e, (i, j) in enumerate(pairs):  # marginal: probability that the first candidate of the pair wins
        a_eq[e + 1] = first_wins[:, e]
        b_eq[e + 1] = 0.5 if eps[i] == eps[j] else (q if eps[i] else 1 - q)
    c = np.array(shares)
    lo = linprog(c, A_eq=a_eq, b_eq=b_eq, bounds=(0, None), method="highs")
    hi = linprog(-c, A_eq=a_eq, b_eq=b_eq, bounds=(0, None), method="highs")
    assert lo.status == 0 and hi.status == 0, (n, k, q, lo.message, hi.message)
    return float(lo.fun), float(-hi.fun)


class Grid:
    """a_min and a_max on a grid of q, interpolated linearly. Both are piecewise linear in q (the marginals enter the linear
    program through its right-hand side), so a fine grid is accurate; the error of the interpolation is checked in the tests."""

    def __init__(self, n: int, points: int = 101, cache: Path | None = None):
        self.n = n
        self.qs = [0.5 + 0.5 * i / (points - 1) for i in range(points)]
        if cache is not None and cache.exists():
            data = json.loads(cache.read_text())
            if data["n"] == n and data["points"] == points:
                self.lo = {int(k): v for k, v in data["lo"].items()}
                self.hi = {int(k): v for k, v in data["hi"].items()}
                return
        self.lo = {k: [] for k in range(n + 1)}
        self.hi = {k: [] for k in range(n + 1)}
        for k in range(n + 1):
            for i, q in enumerate(self.qs):
                a, b = extremes(n, k, q)
                self.lo[k].append(a)
                self.hi[k].append(b)
            print(f"  grid N={n} k={k} done", flush=True)
        if cache is not None:
            cache.write_text(json.dumps({"n": n, "points": points, "lo": self.lo, "hi": self.hi}))

    def _interp(self, table, q):
        x = (min(max(q, 0.5), 1.0) - 0.5) * 2 * (len(self.qs) - 1)
        i = min(int(x), len(self.qs) - 2)
        f = x - i
        return table[i] * (1 - f) + table[i + 1] * f

    def a_min(self, k, q):
        return self._interp(self.lo[k], q)

    def a_max(self, k, q):
        return self._interp(self.hi[k], q)


def worst_case_gap(grid: Grid):
    def fn(prof, q):
        answers, eps = jp.canonical(prof)
        return grid.a_min(prof[0], q) - jp.plurality_correct_prob(answers, eps)
    return fn


def best_case_gap(grid: Grid):
    def fn(prof, q):
        answers, eps = jp.canonical(prof)
        return grid.a_max(prof[0], q) - jp.plurality_correct_prob(answers, eps)
    return fn


def main() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import random
    from collections import Counter, defaultdict

    import stat_robustness as sr

    recs = sr.load(ROOT / "outputs")
    out: dict = {"grids": {}}
    macros: list[str] = []
    for n, het, tag in ((3, False, "Hom"), (6, True, "Het")):
        rows = [r for r in recs if r["het"] == het and r["N"] == n]
        counts = Counter(r["prof"] for r in rows)
        grid = Grid(n, points=101 if n == 3 else 51, cache=ROOT / "outputs" / f"judge_dependence_grid_N{n}.json")
        q_ind = jp.break_even(counts)
        q_worst = jp.break_even(counts, worst_case_gap(grid))
        q_best = jp.break_even(counts, best_case_gap(grid))
        groups: dict = defaultdict(Counter)
        for r in rows:
            groups[r["cluster"]][r["prof"]] += 1
        gl = list(groups.values())
        rng = random.Random(20260102 + n)
        boot_w = []
        for _ in range(400):
            tot: Counter = Counter()
            for g in rng.choices(gl, k=len(gl)):
                tot.update(g)
            boot_w.append(jp.break_even(tot, worst_case_gap(grid)))
        boot_w.sort()
        ci = [boot_w[10], boot_w[389]]
        print(f"{tag}: independent {q_ind:.3f}, worst {q_worst:.3f}, best {q_best:.3f}; bootstrapping", flush=True)
        out[tag] = {"n": len(rows), "independent": q_ind, "worst_case": q_worst, "best_case": q_best, "worst_case_ci95": ci}
        print(tag, out[tag])
        macros += [f"\\def\\Dep{tag}Ind{{{q_ind:.3f}}}", f"\\def\\Dep{tag}Worst{{{q_worst:.3f}}}",
                   f"\\def\\Dep{tag}WorstLo{{{ci[0]:.3f}}}", f"\\def\\Dep{tag}WorstHi{{{ci[1]:.3f}}}"]
    # extremes at a few q, for the table in the supplement
    table = []
    for n in (3, 4, 5, 6):
        for k in range(1, n):
            lo, hi = extremes(n, k, 0.8)
            table.append(f"{n} & {k} & {jp._cop_k(n, k, 0.8):.3f} & {lo:.3f} & {hi:.3f} \\\\")
            out.setdefault("extremes_q08", []).append({"N": n, "k": k, "independent": jp._cop_k(n, k, 0.8), "min": lo, "max": hi})
    macros.append("\\def\\DepRows{" + "\n".join(table) + "}")
    (ROOT / "outputs" / "judge_dependence.json").write_text(json.dumps(out, indent=1))
    (ROOT / "manuscript" / "Dependence_data.tex").write_text("\n".join(macros) + "\n")
    print("wrote outputs/judge_dependence.json and manuscript/Dependence_data.tex")


if __name__ == "__main__":
    main()
