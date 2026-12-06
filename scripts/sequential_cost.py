"""Optimal sequential buying of pairwise comparisons at a fee, when all answers differ (offline, standard library only).

Model (Proposition "vote-first" of the paper, distinct wrong answers): N independent candidates, each correct with probability p;
a repeated answer would be certainly correct, so a judge is only useful when all answers differ, where at most one candidate
is correct. A comparison of candidates a and b names the lone correct candidate with probability q if it is one of them, and
is a fair coin otherwise. Each pair can be bought once (a deterministic judge repeated on the same prompt is not independent).
A policy chooses pairs one at a time, may stop at any point and returns a candidate; the value is
accuracy - c * (number of comparisons), c = fee / value of a correct answer.

Exact dynamic programming over the 3^(N(N-1)/2) histories (pair unobserved, first wins, second wins). With unnormalised
weights w_i(h) = Pr(candidate i is the lone correct one and the outcomes h occur) the value of a history is
    V(h) = max( max_i w_i(h),  -c Z(h) + max_e sum_o V(h, e, o) ),   Z(h) = sum_i w_i(h) + w_none(h),
so no normalisation is needed and V(empty) is the all-answers-differ part of the expected value.

    python3 scripts/sequential_cost.py     # writes outputs/sequential_cost.json and manuscript/Sequential_data.tex
"""

from __future__ import annotations

import itertools
import json
import sys
from functools import lru_cache
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_profiles as jp  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def solve(n: int, p: float, q: float, c: float) -> tuple[float, float]:
    """(value, expected number of comparisons) of the optimal policy, over all problems (a repeated answer needs no judge)."""
    pairs = list(itertools.combinations(range(n), 2))
    base = p * (1 - p) ** (n - 1)
    none = (1 - p) ** n

    def p_first(i: int, e: int) -> float:  # probability that the first candidate of pair e wins, given that i is the lone correct one
        a, b = pairs[e]
        return q if i == a else (1 - q if i == b else 0.5)

    @lru_cache(maxsize=None)
    def best(state: tuple[int, ...]) -> tuple[float, float]:
        weights = [base] * n
        w_none = none
        for e, s in enumerate(state):
            if s == 0:
                continue
            w_none *= 0.5
            for i in range(n):
                pf = p_first(i, e)
                weights[i] *= pf if s == 1 else 1 - pf
        stop = max(weights)
        z = sum(weights) + w_none
        top_value, top_count = stop, 0.0
        for e, s in enumerate(state):
            if s:
                continue
            value, count = -c * z, z
            for outcome in (1, 2):
                v, k = best(state[:e] + (outcome,) + state[e + 1:])
                value, count = value + v, count + k
            if value > top_value + 1e-15:
                top_value, top_count = value, count
        return top_value, top_count

    v0, k0 = best((0,) * len(pairs))
    return (1 - (1 - p) ** n - n * p * (1 - p) ** (n - 1)) + v0, k0


def vote_value(n: int, p: float) -> float:
    return 1 - (1 - p) ** n - (n - 1) * p * (1 - p) ** (n - 1)


def rule_h(n: int, p: float, q: float, c: float) -> tuple[float, float]:
    """Vote first, judge every pair only when all answers differ (the policy of the vote-first proposition)."""
    p_distinct = (1 - p) ** n + n * p * (1 - p) ** (n - 1)
    acc = 1 - p_distinct + n * p * (1 - p) ** (n - 1) * jp._cop_k(n, 1, q)
    calls = comb(n, 2) * p_distinct
    return acc - c * calls, calls


def stop_fee(n: int, p: float, q: float) -> float:
    """Smallest fee at which buying nothing is optimal (bisection; the number of comparisons is nonincreasing in the fee)."""
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if solve(n, p, q, mid)[1] > 1e-12:
            lo = mid
        else:
            hi = mid
    return hi


def main() -> None:
    p, q = 0.5, 0.8
    fees = [0.0, 0.005, 0.01, 0.02, 0.05]
    out: dict = {"p": p, "q": q, "fees": fees, "rows": [], "thresholds": []}
    rows, thr = [], []
    for n in (3, 4, 5):
        for c in fees:
            uv, uh, (uo, ko) = vote_value(n, p), rule_h(n, p, q, c)[0], solve(n, p, q, c)
            kh = rule_h(n, p, q, c)[1]
            out["rows"].append({"N": n, "c": c, "vote": uv, "rule_h": uh, "optimal": uo, "calls_optimal": ko, "calls_rule_h": kh})
            rows.append(f"{n} & {c:.3f} & {100 * uv:.2f} & {100 * uh:.2f} & {100 * uo:.2f} & {ko:.2f} & {kh:.2f} \\\\")
        p_distinct = (1 - p) ** n + n * p * (1 - p) ** (n - 1)
        gain = n * p * (1 - p) ** (n - 1) * jp._cop_k(n, 1, q) - p * (1 - p) ** (n - 1)
        c_h = gain / (comb(n, 2) * p_distinct)  # fee above which vote-first loses to voting
        c_stop = stop_fee(n, p, q)
        out["thresholds"].append({"N": n, "fee_rule_h_equals_vote": c_h, "fee_buy_nothing": c_stop})
        thr.append(f"{n} & {c_h:.4f} & {c_stop:.4f} \\\\")
    def at(n: int, c: float) -> dict:
        return next(r for r in out["rows"] if r["N"] == n and abs(r["c"] - c) < 1e-12)

    gain3 = 100 * (at(3, 0.02)["optimal"] - at(3, 0.02)["rule_h"])
    gain4 = 100 * (at(4, 0.05)["optimal"] - at(4, 0.05)["rule_h"])
    # pairs bought per all-answers-differ problem, at fee 0.01, over a grid: N-1 for N = 3 and 4
    out["grid_pairs_bought"] = []
    for n in (3, 4):
        for pg in (0.3, 0.5, 0.7):
            for qg in (0.7, 0.8, 0.9):
                p_distinct = (1 - pg) ** n + n * pg * (1 - pg) ** (n - 1)
                out["grid_pairs_bought"].append({"N": n, "p": pg, "q": qg, "pairs": solve(n, pg, qg, 0.01)[1] / p_distinct})
    thresholds = {w: out["thresholds"][i]["fee_rule_h_equals_vote"] for i, w in enumerate(("Three", "Four", "Five"))}
    macros = [f"\\def\\SeqP{{{p}}}", f"\\def\\SeqQ{{{q}}}", f"\\def\\SeqGainThree{{{gain3:.1f}}}", f"\\def\\SeqGainFour{{{gain4:.1f}}}"]
    macros += [f"\\def\\SeqCH{w}{{{v:.2f}}}" for w, v in thresholds.items()]
    macros += [f"\\def\\SeqRows{{{chr(10).join(rows)}}}", f"\\def\\SeqThrRows{{{chr(10).join(thr)}}}"]
    dest = ROOT / "outputs" / "sequential_cost.json"
    dest.write_text(json.dumps(out, indent=1))
    (ROOT / "manuscript" / "Sequential_data.tex").write_text("\n".join(macros) + "\n")
    print("wrote", dest, "and manuscript/Sequential_data.tex")
    for r in out["rows"]:
        print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})
    print(out["thresholds"])


if __name__ == "__main__":
    main()
