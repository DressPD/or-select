"""Statistical robustness checks for the OR-Select audit (offline, zero API calls, pure standard library).

    python3 scripts/stat_robustness.py [--outputs DIR] [--boot 10000] [--margin 2.0]

Reads the stored runs (default: <repo>/outputs; GPQA files are git-ignored, so pass the main checkout's outputs/
from a worktree) and writes outputs/stat_robustness.json plus a printed report. It does NOT touch the manuscript.

Checks
  1. Paired differences vs plurality (self-consistency): exact and mid-p McNemar, Wald and cluster-bootstrap CIs,
     equivalence (90% CI inside +-margin), minimum detectable difference at 80% power.
  2. Primary family (Rule H and Copeland vs plurality, homogeneous and heterogeneous) with Holm correction.
  3. Heterogeneity of the OR-Select-vs-plurality effect across tracks (Monte Carlo conditional test).
  4. Cochran's Q across selectors on the same problems.
  5. Recovery ratio with bootstrap interval.
  6. RewardBench: stratified bootstrap of the mean of category means, and an exact test against the break-even q*.
  7. Model validation: overdispersion of the per-problem number of correct candidates, ICC, effective number of votes.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOAD_INFO: dict = {}  # facts about the load step, written to the JSON and quoted by the macros

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import judge_threshold_theory as th  # noqa: E402
from hybrid_rule import TRACKS as HYB_TRACKS, select  # noqa: E402
import judge_profiles as jp  # noqa: E402
from or_select.reward_bench import CATEGORIES, category_for_subset, score_summary  # noqa: E402

TRACKS = list(HYB_TRACKS) + [
    ("GPQA", "gpqa_benchmark.json", "gpqa", False),
    ("GPQA", "gpqa_heterogeneous.json", "gpqa", True),
]


# ----------------------------------------------------------------------------- basic exact helpers
def binom_pmf(k: int, n: int, p: float = 0.5) -> float:
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def mcnemar_exact(b: int, c: int) -> float | None:
    m = b + c
    if m == 0:
        return None
    k = min(b, c)
    return min(1.0, 2 * sum(binom_pmf(i, m) for i in range(k + 1)))


def mcnemar_midp(b: int, c: int) -> float | None:
    m = b + c
    if m == 0:
        return None
    k = min(b, c)
    if 2 * k == m:
        return max(0.0, 1.0 - binom_pmf(k, m))
    return min(1.0, 2 * sum(binom_pmf(i, m) for i in range(k)) + binom_pmf(k, m))


@functools.lru_cache(maxsize=None)
def _reject_region(m: int, alpha: float) -> tuple[int, ...]:
    return tuple(k for k in range(m + 1) if min(1.0, 2 * sum(binom_pmf(i, m) for i in range(min(k, m - k) + 1))) <= alpha)


def power_exact_mcnemar(m: int, theta: float, alpha: float = 0.05) -> float:
    """Power of the exact two-sided sign test with m discordant pairs when P(b-type) = theta."""
    if m == 0:
        return 0.0
    return sum(binom_pmf(k, m, theta) for k in _reject_region(m, alpha))


def mde_pp(n: int, m: int, power: float = 0.8) -> float | None:
    """Smallest true paired difference (percentage points) detected with the given power, for n problems and
    m discordant pairs (discordant rate held at the observed value)."""
    if m == 0:
        return None
    pi = m / n
    d = 0.001
    while d < pi:  # |diff| cannot exceed the discordant rate
        theta = 0.5 + d / (2 * pi)
        if power_exact_mcnemar(m, theta) >= power:
            return 100 * d
        d += 0.001
    return None


def chi2_sf_df3(x: float) -> float:
    return math.erfc(math.sqrt(x / 2)) + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)


def holm(pvals: list[float | None]) -> list[float | None]:
    idx = [i for i, p in enumerate(pvals) if p is not None]
    order = sorted(idx, key=lambda i: pvals[i])
    out: list[float | None] = [None] * len(pvals)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * pvals[i]))
        out[i] = running
    return out


def pct_ci(vals: list[float], lo: float, hi: float) -> tuple[float, float]:
    s = sorted(vals)
    return s[max(0, int(lo * len(s)))], s[min(len(s) - 1, int(hi * len(s)) - 1)]


# ----------------------------------------------------------------------------- data
def mmlu_blocks(data_dir: Path) -> tuple[dict[str, int], dict]:
    """Map each MMLU-Pro query to its block of five consecutive questions, from data/mmlu_pro_sample.jsonl, and verify that
    every block holds five consecutive question ids from one subject (the sampling unit of that track)."""
    path = data_dir / "mmlu_pro_sample.jsonl"
    if not path.exists():
        return {}, {"checked": False}
    items = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    blocks = {it["query"]: i // 5 for i, it in enumerate(items)}
    nb = (len(items) + 4) // 5
    single_subject = contiguous = 0
    for b in range(nb):
        chunk = items[5 * b: 5 * b + 5]
        ids = [int(c["unique_id"].rsplit("_", 1)[1]) for c in chunk]
        single_subject += int(len(chunk) == 5 and len({c["subject"] for c in chunk}) == 1)
        contiguous += int(ids == list(range(ids[0], ids[0] + len(ids))))  # question ids may skip a number inside a block
    return blocks, {"checked": True, "items": len(items), "blocks": nb, "single_subject_blocks": single_subject,
                    "id_contiguous_blocks": contiguous}


def load(outdir: Path, data_dir: Path | None = None) -> list[dict]:
    recs = []
    mm_blocks, mm_check = mmlu_blocks(data_dir or ROOT / "data")
    print("MMLU-Pro block check:", mm_check)
    unmatched = swallowed = out_of_order = missing_pairs = 0
    if not mm_check.get("checked"):
        print("WARNING: data/mmlu_pro_sample.jsonl not found; MMLU-Pro rows become singleton clusters and the intervals are too narrow", file=sys.stderr)
    for label, fname, kind, het in TRACKS:
        path = outdir / fname
        if not path.exists():
            print(f"[skip] {fname} not found", file=sys.stderr)
            continue
        for idx, row in enumerate(json.loads(path.read_text())["results"]):
            if "error" in row or row.get("judge_version") != "short-answer" or not row.get("candidates"):
                continue
            ans = [th.EXTRACT[kind](c["text"]) for c in row["candidates"]]
            ok = [bool(th.CORRECT[kind](a_, row["ground_truth"])) for a_ in ans]
            credit = mixed = 0
            if row.get("judgments") and row["judgments"].get("pairwise"):
                pw = row["judgments"]["pairwise"]
                for a_i, a_ok in enumerate(ok):
                    for b_i, b_ok in enumerate(ok):
                        if a_ok and not b_ok:
                            w = pw.get(f"c{a_i}|c{b_i}")
                            if w is None:
                                missing_pairs += 1
                            else:  # binary credit for preferring the correct candidate of a mixed pair
                                credit += 1.0 if w > 0.5 else 0.5 if w == 0.5 else 0.0
                                mixed += 1
            rec = {
                "prof": jp.profile(ans, ok), "mx_credit": credit, "mx_pairs": mixed,
                "track": f"{'het' if het else 'hom'}|{label}", "het": het, "label": label, "idx": idx,
                # MMLU-Pro items come in blocks of five consecutive questions (verified against the sample file by query text).
                "cluster": f"{label}|{mm_blocks[row['query']]}" if label == "MMLU-Pro" and row["query"] in mm_blocks else f"{label}|{idx}",
                "k": sum(ok), "N": len(ok),
                "sc": bool(row["self_consistency"]["correct"]),
                "ors": bool(row["or_select"]["correct"]) if isinstance(row.get("or_select"), dict) and "correct" in row["or_select"] else None,
                "hyb": None, "cop": None,
            }
            if row.get("judgments") and (row["judgments"].get("pairwise")):
                try:
                    hyb, cop, *_ = select(row, kind)
                    rec["hyb"], rec["cop"] = ok[hyb], ok[cop]
                except (KeyError, ValueError, IndexError, TypeError):  # a malformed row stays unjudged, and is counted
                    swallowed += 1
            if label == "MMLU-Pro":
                unmatched += row["query"] not in mm_blocks
                out_of_order += row["query"] in mm_blocks and mm_blocks[row["query"]] != idx // 5
            recs.append(rec)
    if mm_check.get("checked"):
        print(f"MMLU-Pro rows without a sample-file match (treated as singleton clusters): {unmatched}; rows out of sample order: {out_of_order}")
    if swallowed:
        print(f"WARNING: {swallowed} judged rows could not be scored by Rule H/Copeland and are excluded from those comparisons", file=sys.stderr)
    if missing_pairs:
        print(f"WARNING: {missing_pairs} mixed-pair judgments are missing from the stored matrices and are excluded from the mixed-pair accuracy", file=sys.stderr)
    LOAD_INFO.update({"mmlu_check": mm_check, "mmlu_unmatched": unmatched, "mmlu_out_of_order": out_of_order,
                      "unscorable_judged_rows": swallowed, "missing_mixed_pair_keys": missing_pairs})
    return recs


# ----------------------------------------------------------------------------- paired analysis
def paired(recs: list[dict], a: str, b: str, boot: int, margin: float, rng: random.Random) -> dict:
    rows = [r for r in recs if r[a] is not None and r[b] is not None]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    nb = sum(1 for r in rows if r[a] and not r[b])
    nc = sum(1 for r in rows if r[b] and not r[a])
    m = nb + nc
    diff = (nb - nc) / n
    var = (m - (nb - nc) ** 2 / n) / n**2
    wald = (diff - 1.96 * math.sqrt(var), diff + 1.96 * math.sqrt(var))
    groups: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        g = groups[r["cluster"]]
        g[0] += int(bool(r[a])) - int(bool(r[b]))
        g[1] += 1
    gl = list(groups.values())
    ds = []
    for _ in range(boot):
        s = z = 0
        for g in rng.choices(gl, k=len(gl)):
            s += g[0]
            z += g[1]
        ds.append(s / z)
    ci95 = pct_ci(ds, 0.025, 0.975)
    ci90 = pct_ci(ds, 0.05, 0.95)
    return {
        "n": n, "b": nb, "c": nc, "diff_pp": 100 * diff,
        "p_exact": mcnemar_exact(nb, nc), "p_mid": mcnemar_midp(nb, nc),
        "wald_ci95_pp": [100 * wald[0], 100 * wald[1]],
        "boot_ci95_pp": [100 * ci95[0], 100 * ci95[1]],
        "equivalent_within_margin": bool(ci90[0] > -margin / 100 and ci90[1] < margin / 100),
        "boot_ci90_pp": [100 * ci90[0], 100 * ci90[1]],
        "mde80_pp": mde_pp(n, m), "discordant_rate": m / n,
        "power_at_2pp": power_exact_mcnemar(m, 0.5 + 0.02 / (2 * (m / n))) if m and m / n > 0.02 else None,
    }


def heterogeneity(recs: list[dict], a: str, b: str, sims: int, rng: random.Random) -> dict:
    per = defaultdict(lambda: [0, 0])
    for r in recs:
        if r[a] is None or r[b] is None:
            continue
        per[r["track"]][0] += int(bool(r[a]) and not r[b])
        per[r["track"]][1] += int(bool(r[b]) and not r[a])
    tr = [(t, v[0], v[0] + v[1]) for t, v in per.items() if v[0] + v[1] > 0]
    B = sum(x[1] for x in tr)
    M = sum(x[2] for x in tr)
    if len(tr) < 2 or M == 0:
        return {"tracks": len(tr)}
    th_ = B / M

    def stat(counts):
        return sum((c - m * th_) ** 2 / (m * th_ * (1 - th_)) for (_, _, m), c in zip(tr, counts)) if 0 < th_ < 1 else 0.0

    q0 = stat([x[1] for x in tr])
    ge = 0
    for _ in range(sims):
        sim = [sum(rng.random() < th_ for _ in range(m)) for (_, _, m) in tr]
        ge += stat(sim) >= q0 - 1e-12
    return {"tracks": len(tr), "Q": q0, "p_mc": (ge + 1) / (sims + 1), "per_track": {t: [b_, m - b_] for t, b_, m in tr}}


def cochran_q(recs: list[dict], sels: list[str]) -> dict:
    rows = [r for r in recs if all(r[s] is not None for s in sels)]
    k = len(sels)
    if not rows:
        return {}
    Cj = [sum(int(bool(r[s])) for r in rows) for s in sels]
    Ri = [sum(int(bool(r[s])) for s in sels) for r in rows]
    T = sum(Cj)
    den = k * T - sum(x * x for x in Ri)
    if den == 0:
        return {"n": len(rows), "Q": 0.0, "p": 1.0, "acc": [100 * c / len(rows) for c in Cj]}
    q = (k - 1) * (k * sum(c * c for c in Cj) - T * T) / den
    return {"n": len(rows), "selectors": sels, "Q": q, "p": chi2_sf_df3(q) if k == 4 else None,
            "acc": [100 * c / len(rows) for c in Cj]}


def recovery(rows: list[dict], boot: int, rng: random.Random) -> dict:
    def stat(sample):
        n = len(sample)
        floor = sum(r["k"] / r["N"] for r in sample) / n
        oracle = sum(r["k"] > 0 for r in sample) / n
        if oracle - floor <= 1e-9:
            return None
        sc = sum(r["sc"] for r in sample) / n
        ors = sum(bool(r["ors"]) for r in sample) / n
        return (sc - floor) / (oracle - floor), (ors - floor) / (oracle - floor)  # (plurality, OR-Select)

    pts = stat(rows)
    if pts is None:
        return {}
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r["cluster"]].append(r)
    gl = list(groups.values())
    res = []
    for _ in range(boot):
        s = [r for g in rng.choices(gl, k=len(gl)) for r in g]
        v = stat(s)
        if v:
            res.append(v)
    return {"n": len(rows), "sc": 100 * pts[0], "or": 100 * pts[1],
            "sc_ci": [100 * x for x in pct_ci([v[0] for v in res], 0.025, 0.975)],
            "or_ci": [100 * x for x in pct_ci([v[1] for v in res], 0.025, 0.975)],
            "diff": 100 * (pts[1] - pts[0]),  # OR-Select minus plurality, paired over the same resamples
            "diff_ci": [100 * x for x in pct_ci([v[1] - v[0] for v in res], 0.025, 0.975)],
            "valid_resamples": len(res)}


def paid_judge_prediction(rows: list[dict], outdir: Path, manuscript_dir: Path) -> dict:
    """Predicted Copeland-minus-plurality gain of each paid judge, from the answer profiles of exactly the homogeneous problems it
    judged (its stored pair keys identify them), at its soft-score mixed-pair accuracy, against the observed gain."""
    strong_file = manuscript_dir / "Strong_data.tex"
    strong = strong_file.read_text() if strong_file.exists() else ""

    def macro(name: str):
        m = re.search(r"\\def\\%s\{([-0-9.]+)\}" % name, strong)
        return float(m.group(1)) if m else None

    out = {}
    for who, fname, key in (("Luna", "strong_judge_openai_gpt_5_6_luna.json", "StLunaHom"), ("Haiku", "strong_judge_anthropic_claude_haiku_5_5.json", "StHaikuHom")):
        path = outdir / fname
        q_soft, cop, sc = macro(key + "Q"), macro(key + "Cop"), macro(key + "SC")
        if not path.exists() or None in (q_soft, cop, sc):
            continue
        seen: dict = defaultdict(set)
        for k_ in json.loads(path.read_text()).get("pair", {}):
            parts = k_.split("|")
            if parts[0] == "hom":
                seen[(parts[1], int(parts[2]))].add((parts[3], parts[4]))
        covered = {pid for pid, pairs in seen.items() if len(pairs) >= 3}  # all three pairs of an N = 3 pool judged
        counts = Counter(r["prof"] for r in rows if r["N"] == 3 and (r["label"], r["idx"]) in covered)
        if counts:
            out[who] = {"problems": sum(counts.values()), "q_soft": q_soft, "predicted_gain_pp": 100 * jp.mean_gap(counts, q_soft),
                        "observed_gain_pp": cop - sc}
    return out


PROFILE_NAMES = {
    (3, ()): "three correct", (2, (1,)): "two correct", (1, (1, 1)): "one correct, wrong answers differ",
    (1, (2,)): "one correct, wrong answers agree", (0, (1, 1, 1)): "none correct, all differ",
    (0, (2, 1)): "none correct, two agree", (0, (3,)): "none correct, all agree",
}


def profile_breakeven(rows: list[dict], boot: int, rng: random.Random, n_cand: int = 3) -> dict:
    """Break-even from the observed answer profiles of the pools with n_cand candidates (any wrong-answer pattern, any
    dependence between candidates), under independent comparisons and, for n_cand = 3 only, under the worst case over every
    dependence between judge errors (the Frechet bounds are proved for three candidates)."""
    rows = [r for r in rows if r["N"] == n_cand]
    if not rows:
        return {}
    counts = Counter(r["prof"] for r in rows)
    q_ind = jp.break_even(counts)
    worst = n_cand == 3
    q_rob = jp.break_even(counts, jp.robust_gap_min) if worst else None
    se = jp.z_se(counts, q_ind)
    groups: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        groups[r["cluster"]][r["prof"]] += 1
    gl = list(groups.values())
    qi, qr = [], []
    for _ in range(boot):
        tot: Counter = Counter()
        for g in rng.choices(gl, k=len(gl)):
            tot.update(g)
        qi.append(jp.break_even(tot))
        if worst:
            qr.append(jp.break_even(tot, jp.robust_gap_min))
    # binary accuracy of the stored judge on mixed pairs (credit 1 when it prefers the correct candidate, 1/2 on a tie)
    jrows = [r for r in rows if r["mx_pairs"] > 0]
    mg: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for r in jrows:
        mg[r["cluster"]][0] += r["mx_credit"]
        mg[r["cluster"]][1] += r["mx_pairs"]
    ml = list(mg.values())
    qhat = sum(g[0] for g in ml) / sum(g[1] for g in ml) if ml else None
    qb = []
    for _ in range(boot):
        draw = rng.choices(ml, k=len(ml))
        pairs = sum(g[1] for g in draw)
        if pairs:
            qb.append(sum(g[0] for g in draw) / pairs)
    out = {
        "n": len(rows), "counts": {str(k): v for k, v in sorted(counts.items())},
        "k1_total": sum(v for (k, _), v in counts.items() if k == 1), "k1_collided": counts.get((1, (2,)), 0),
        "q_independent": q_ind, "q_independent_boot_ci95": list(pct_ci(qi, 0.025, 0.975)),
        "q_independent_se_z": se,
        "q_independent_z_ci95": ([max(0.5, q_ind - 1.96 * se), min(1.0, q_ind + 1.96 * se)] if se == se else None),
    }
    if worst:
        out.update({"q_worst_case": q_rob, "q_worst_case_boot_ci95": list(pct_ci(qr, 0.025, 0.975))})
    if qhat is not None:
        out.update({"mixed_pair_accuracy": qhat, "mixed_pair_accuracy_ci95": list(pct_ci(qb, 0.025, 0.975)),
                    "mixed_pairs": int(sum(g[1] for g in ml)), "mixed_pair_problems": len(jrows)})
    return out


# ----------------------------------------------------------------------------- model validation
def overdispersion(rows: list[dict], boot: int, sims: int, rng: random.Random) -> dict:
    if not rows:
        return {}
    N = max(set(r["N"] for r in rows), key=[r["N"] for r in rows].count)
    rows = [r for r in rows if r["N"] == N]
    by_track: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        by_track[r["track"]].append(r["k"])

    def rho_hat(ks_by_track):
        # method-of-moments intra-class correlation, pooled within track (removes between-track difficulty)
        num = den = 0.0
        for ks in ks_by_track.values():
            n = len(ks)
            if n < 2:
                continue
            p = sum(ks) / (n * N)
            if p in (0.0, 1.0):
                continue
            var = sum((k - N * p) ** 2 for k in ks) / (n - 1)
            num += n * var / (N * p * (1 - p))
            den += n
        return (num / den - 1) / (N - 1) if den else float("nan")

    point = rho_hat(by_track)
    boots = []
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r["cluster"]].append(r)
    gl = list(groups.values())
    for _ in range(boot):
        bt: dict[str, list[int]] = defaultdict(list)
        for g in rng.choices(gl, k=len(gl)):
            for r in g:
                bt[r["track"]].append(r["k"])
        v = rho_hat(bt)
        if v == v:
            boots.append(v)
    # Monte Carlo test of the independent-binomial null (track-specific p)
    ge = 0
    for _ in range(sims):
        sim = {t: [sum(rng.random() < sum(ks) / (len(ks) * N) for _ in range(N)) for _ in ks] for t, ks in by_track.items()}
        ge += rho_hat(sim) >= point - 1e-12
    lo, hi = pct_ci(boots, 0.025, 0.975)
    neff = lambda r: N / (1 + (N - 1) * r)  # noqa: E731
    return {"N": N, "n": len(rows), "rho": point, "rho_ci95": [lo, hi], "p_binomial_null": (ge + 1) / (sims + 1), "sims": sims,
            "n_eff": neff(point), "n_eff_ci95": [neff(hi), neff(lo)]}


# ----------------------------------------------------------------------------- break-even and RewardBench
def q_star(p: float) -> float:
    return 2 * (1 + 2 * p) / (1 + 4 * p + math.sqrt(9 + 8 * p - 16 * p * p))


def q_from_ratio(r: float) -> float:
    """Unique q in (1/2, 1) with A(q)/B(q) = r, A=(2q-1)(q+1), B=(3-2q)(1-q); A/B increases from 0 to infinity."""
    lo, hi = 0.5, 1.0 - 1e-12
    for _ in range(200):
        mid = (lo + hi) / 2
        a, b = (2 * mid - 1) * (mid + 1), (3 - 2 * mid) * (1 - mid)
        if a / b < r:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def h_prime(q: float) -> float:
    """Derivative of h = A/B with A=(2q-1)(q+1), B=(3-2q)(1-q): h' = (A'B - AB')/B^2, A' = 4q+1, B' = 4q-5."""
    a, b = (2 * q - 1) * (q + 1), (3 - 2 * q) * (1 - q)
    return ((4 * q + 1) * b - a * (4 * q - 5)) / b**2


def qstar_delta_se(n1: int, n2: int, n: int) -> float:
    """Delta-method standard error of the plug-in break-even (Proposition: plug-in break-even):
    Var(r_hat) = pi2 (pi1 + pi2) / (n pi1^3), q_hat* = h^{-1}(r_hat), so se = sqrt(Var(r_hat)) / h'(q_hat*)."""
    p1, p2 = n1 / n, n2 / n
    return math.sqrt(p2 * (p1 + p2) / (n * p1**3)) / h_prime(q_from_ratio(n2 / n1))


def empirical_breakeven(rows: list[dict], boot: int, rng: random.Random) -> dict:
    """Distribution-free break-even for N=3 pools. With n_k problems having exactly k correct candidates,
    Delta(q) = [n1*A(q) - n2*B(q)] / (3n), so judging everywhere beats plurality iff A/B > n2/n1 (Theorem 2 with F = the
    empirical difficulty distribution). Plug-in estimate with a problem-cluster bootstrap interval; also the single-p
    threshold and the Beta-mixture threshold implied by the within-track ICC, for comparison."""
    rows = [r for r in rows if r["N"] == 3]
    if not rows:
        return {}
    cnt = [sum(1 for r in rows if r["k"] == k) for k in range(4)]
    n1, n2 = cnt[1], cnt[2]
    if n1 == 0:
        return {}
    pbar = sum(r["k"] for r in rows) / (3 * len(rows))
    groups: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        groups[r["cluster"]].append(r["k"])
    gl = list(groups.values())
    qs = []
    for _ in range(boot):
        c1 = c2 = 0
        for g in rng.choices(gl, k=len(gl)):
            for k in g:
                c1 += k == 1
                c2 += k == 2
        if c1:
            qs.append(q_from_ratio(c2 / c1))
    return {"n": len(rows), "counts_k0_k3": cnt, "pbar": pbar, "ratio_n2_n1": n2 / n1,
            "q_star_empirical": q_from_ratio(n2 / n1), "q_star_ci95": list(pct_ci(qs, 0.025, 0.975)),
            "q_star_single_p": q_star(pbar)}


def rewardbench(outdir: Path, boot: int, rng: random.Random) -> dict:
    path = outdir / "reward_bench_benchmark.json"
    if not path.exists():
        return {}
    rows = [r for r in json.loads(path.read_text())["results"] if "correct" in r and "subset" in r]
    pt = score_summary(rows)["overall_accuracy"]
    by_sub: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_sub[r["subset"]].append(r)
    vals = []
    for _ in range(boot):
        s = [x for g in by_sub.values() for x in rng.choices(g, k=len(g))]
        vals.append(score_summary(s)["overall_accuracy"])
    k, n = sum(r["correct"] for r in rows), len(rows)
    return {"n": n, "overall_mean_of_category_means": 100 * pt, "strat_boot_ci95": [100 * x for x in pct_ci(vals, 0.025, 0.975)],
            "micro": 100 * k / n,
            "note": "RewardBench measures human-preference agreement, not the binary correct-vs-wrong q of the theorem."}


def write_macros(res: dict, dest: Path, margin: float) -> None:
    """Generated LaTeX macros and table body for the manuscript (supplement table + numbers quoted in the text)."""
    L = ["% Generated by scripts/stat_robustness.py -- do not hand-edit."]
    fp = lambda p: "--" if p is None else ("$<$0.001" if p < 0.001 else f"{p:.3f}")  # noqa: E731
    names = {"or": "OR-Select", "hyb": "Rule~H", "cop": "Copeland"}
    rows = []
    for key in ("hom|or", "hom|hyb", "hom|cop", "het|or", "het|hyb", "het|cop"):
        v = res["paired"].get(key)
        if not v or not v.get("n"):
            continue
        pool, meth = key.split("|")
        mde = "--" if v["mde80_pp"] is None else f"{v['mde80_pp']:.1f}"
        hl = v.get("p_holm_primary4")
        lo, hi = v["boot_ci95_pp"]
        rows.append(f"{'Hom.' if pool == 'hom' else 'Het.'} & {names[meth]} & {v['n']} & {v['b']}/{v['c']} & {v['diff_pp']:+.1f} & "
                    f"[{lo:+.1f}, {hi:+.1f}] & {fp(v['p_exact'])} & {fp(v['p_mid'])} & {fp(hl)} & {mde} \\\\")
    L.append("\\def\\RobPairedRows{" + "\n".join(rows) + "}")
    for tag in ("hom", "het"):
        T = "Hom" if tag == "hom" else "Het"
        o = res["overdispersion"].get(tag) or {}
        if o:
            L += [f"\\def\\Rob{T}Rho{{{o['rho']:.2f}}}", f"\\def\\Rob{T}RhoLo{{{o['rho_ci95'][0]:.2f}}}", f"\\def\\Rob{T}RhoHi{{{o['rho_ci95'][1]:.2f}}}",
                  f"\\def\\Rob{T}Neff{{{o['n_eff']:.1f}}}", f"\\def\\Rob{T}N{{{o['N']}}}"]
        h = res["heterogeneity"].get(tag) or {}
        if "Q" in h:
            L += [f"\\def\\Rob{T}HetQ{{{h['Q']:.1f}}}", f"\\def\\Rob{T}HetTracks{{{h['tracks']}}}",
                  "\\def\\Rob%sHetP{%s}" % (T, "$<$0.001" if h["p_mc"] < 0.001 else f"{h['p_mc']:.3f}")]
        c = res["cochran"].get(tag) or {}
        if c.get("p") is not None:
            L += [f"\\def\\Rob{T}CochranQ{{{c['Q']:.1f}}}", "\\def\\Rob%sCochranP{%s}" % (T, "$<$0.001" if c["p"] < 0.001 else f"{c['p']:.3f}")]
        rc = res["recovery"].get(tag) or {}
        if rc:
            L += [f"\\def\\Rob{T}RecSC{{{rc['sc']:.1f}}}", f"\\def\\Rob{T}RecSCLo{{{rc['sc_ci'][0]:.1f}}}", f"\\def\\Rob{T}RecSCHi{{{rc['sc_ci'][1]:.1f}}}",
                  f"\\def\\Rob{T}RecOR{{{rc['or']:.1f}}}", f"\\def\\Rob{T}RecORLo{{{rc['or_ci'][0]:.1f}}}", f"\\def\\Rob{T}RecORHi{{{rc['or_ci'][1]:.1f}}}"]
        for key, nm in (("or", "OR"), ("hyb", "H"), ("cop", "Cop")):
            v = res["paired"].get(f"{tag}|{key}") or {}
            if v.get("n"):
                L += [f"\\def\\Rob{T}{nm}Diff{{{v['diff_pp']:+.1f}}}", f"\\def\\Rob{T}{nm}Lo{{{v['boot_ci95_pp'][0]:+.1f}}}",
                      f"\\def\\Rob{T}{nm}Hi{{{v['boot_ci95_pp'][1]:+.1f}}}", "\\def\\Rob%s%sMde{%s}" % (T, nm, "--" if v["mde80_pp"] is None else f"{v['mde80_pp']:.1f}")]
    trk = []
    for name, v in sorted(res.get("per_track", {}).items()):
        if not v.get("n") or v["b"] + v["c"] == 0:
            continue
        pool, lab = name.split("|", 1)
        trk.append(f"{lab} ({'het.' if pool == 'het' else 'hom.'}) & {v['n']} & {v['b']}/{v['c']} & {v['diff_pp']:+.1f} & "
                   f"[{v['boot_ci95_pp'][0]:+.1f}, {v['boot_ci95_pp'][1]:+.1f}] & {fp(v['p_exact'])} \\\\")
    L.append("\\def\\RobTrackRows{" + "\n".join(trk) + "}")
    b = res.get("breakeven") or {}
    if b:
        L += [f"\\def\\RobQstarEmp{{{b['q_star_empirical']:.3f}}}", f"\\def\\RobQstarLo{{{b['q_star_ci95'][0]:.3f}}}", f"\\def\\RobQstarHi{{{b['q_star_ci95'][1]:.3f}}}",
              f"\\def\\RobQstarSingle{{{b['q_star_single_p']:.3f}}}", f"\\def\\RobQstarBeta{{{b.get('q_star_beta_icc', float('nan')):.3f}}}",
              f"\\def\\RobRatio{{{b['ratio_n2_n1']:.2f}}}", f"\\def\\RobCntOne{{{b['counts_k0_k3'][1]}}}", f"\\def\\RobCntTwo{{{b['counts_k0_k3'][2]}}}",
              f"\\def\\RobCntN{{{b['n']}}}", f"\\def\\RobPbar{{{100 * b['pbar']:.1f}}}"]
    pb = res.get("profile_breakeven") or {}
    if pb:
        ci, zi, wi = pb["q_independent_boot_ci95"], pb["q_independent_z_ci95"] or [float("nan")] * 2, pb["q_worst_case_boot_ci95"]
        L += [f"\\def\\RobQProf{{{pb['q_independent']:.3f}}}", f"\\def\\RobQProfLo{{{ci[0]:.3f}}}", f"\\def\\RobQProfHi{{{ci[1]:.3f}}}",
              f"\\def\\RobQProfZLo{{{zi[0]:.3f}}}", f"\\def\\RobQProfZHi{{{zi[1]:.3f}}}",
              f"\\def\\RobQWorst{{{pb['q_worst_case']:.3f}}}", f"\\def\\RobQWorstLo{{{wi[0]:.3f}}}", f"\\def\\RobQWorstHi{{{wi[1]:.3f}}}",
              f"\\def\\RobKOneTotal{{{pb['k1_total']}}}", f"\\def\\RobKOneCollided{{{pb['k1_collided']}}}"]
        if "mixed_pair_accuracy" in pb:
            mq, mc = pb["mixed_pair_accuracy"], pb["mixed_pair_accuracy_ci95"]
            L += [f"\\def\\RobMixQ{{{100 * mq:.1f}}}", f"\\def\\RobMixQLo{{{100 * mc[0]:.1f}}}", f"\\def\\RobMixQHi{{{100 * mc[1]:.1f}}}",
                  f"\\def\\RobMixPairs{{{pb['mixed_pairs']}}}", f"\\def\\RobMixProblems{{{pb['mixed_pair_problems']}}}"]
        for who, d in (res.get("paid_judges") or {}).items():
            L += [f"\\def\\RobPred{who}{{{d['predicted_gain_pp']:+.1f}}}", f"\\def\\RobObs{who}{{{d['observed_gain_pp']:+.1f}}}",
                  f"\\def\\RobSoft{who}{{{d['q_soft']:.2f}}}", f"\\def\\RobPredN{who}{{{d['problems']}}}"]
        ph = res.get("profile_breakeven_het") or {}
        if ph:
            hc, hz = ph["q_independent_boot_ci95"], ph["q_independent_z_ci95"] or [float("nan")] * 2
            L += [f"\\def\\RobQProfHet{{{ph['q_independent']:.3f}}}", f"\\def\\RobQProfHetLo{{{hc[0]:.3f}}}",
                  f"\\def\\RobQProfHetHi{{{hc[1]:.3f}}}", f"\\def\\RobHetProfN{{{ph['n']}}}"]
            if "mixed_pair_accuracy" in ph:
                hm, hmc = ph["mixed_pair_accuracy"], ph["mixed_pair_accuracy_ci95"]
                L += [f"\\def\\RobMixQHet{{{100 * hm:.1f}}}", f"\\def\\RobMixQHetLo{{{100 * hmc[0]:.1f}}}",
                      f"\\def\\RobMixQHetHi{{{100 * hmc[1]:.1f}}}", f"\\def\\RobMixPairsHet{{{ph['mixed_pairs']}}}",
                      f"\\def\\RobMixProblemsHet{{{ph['mixed_pair_problems']}}}"]
        rows_p = []
        for key, name in PROFILE_NAMES.items():
            c = pb["counts"].get(str(key), 0)
            rows_p.append(f"{name} & {c} & {100 * c / pb['n']:.1f} \\\\")
        L.append("\\def\\RobProfileRows{" + "\n".join(rows_p) + "}")
    rb = res.get("rewardbench") or {}
    if rb:
        L += [f"\\def\\RobRBLo{{{rb['strat_boot_ci95'][0]:.1f}}}", f"\\def\\RobRBHi{{{rb['strat_boot_ci95'][1]:.1f}}}"]
    li = res.get("load_info") or {}
    chk = li.get("mmlu_check") or {}
    if chk.get("checked"):
        L += [f"\\def\\RobMmluBlocks{{{chk['blocks']}}}", f"\\def\\RobMmluOoo{{{li.get('mmlu_out_of_order', 0)}}}"]
    for tag in ("hom", "het"):
        T = "Hom" if tag == "hom" else "Het"
        o = res["overdispersion"].get(tag) or {}
        if o and o.get("sims"):
            floor = 1 / (o["sims"] + 1)
            L.append("\\def\\Rob%sOverP{%s}" % (T, f"\\le{floor:.3f}" if o["p_binomial_null"] <= floor + 1e-12 else f"={o['p_binomial_null']:.3f}"))
        c = res["cochran"].get(tag) or {}
        if c.get("acc"):
            for nm, v in zip(("SC", "OR", "Cop", "H"), c["acc"]):
                L.append(f"\\def\\Rob{T}Acc{nm}{{{v:.1f}}}")
        rc = res["recovery"].get(tag) or {}
        if rc.get("diff_ci"):
            L += [f"\\def\\Rob{T}RecDiff{{{rc['diff']:+.1f}}}", f"\\def\\Rob{T}RecDiffLo{{{rc['diff_ci'][0]:+.1f}}}", f"\\def\\Rob{T}RecDiffHi{{{rc['diff_ci'][1]:+.1f}}}"]
    L.append(f"\\def\\RobMargin{{{margin:g}}}")
    dest.write_text("\n".join(L) + "\n")


# ----------------------------------------------------------------------------- main
def fmt_ci(ci) -> str:
    return f"[{ci[0]:+.1f},{ci[1]:+.1f}]"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outputs", type=Path, default=ROOT / "outputs")
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--sims", type=int, default=5000)
    ap.add_argument("--margin", type=float, default=2.0)
    ap.add_argument("--seed", type=int, default=20260101)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    recs = load(a.outputs)
    res: dict = {"seed": a.seed, "boot": a.boot, "margin_pp": a.margin}
    res["load_info"] = LOAD_INFO

    print(f"loaded {len(recs)} valid problem-rows; judged (Rule H/Copeland available): {sum(r['hyb'] is not None for r in recs)}")
    comps = [("or", "OR-Select vs SC (all valid)", "ors"), ("hyb", "Rule H vs SC (judged subset)", "hyb"), ("cop", "Copeland vs SC (judged subset)", "cop")]
    res["paired"] = {}
    prim_keys, prim_p = [], []
    for het in (False, True):
        pool = [r for r in recs if r["het"] == het]
        for key, _, field in comps:
            out = paired(pool, field, "sc", a.boot, a.margin, rng)
            res["paired"][f"{'het' if het else 'hom'}|{key}"] = out
            if key in ("hyb", "cop") and out.get("n"):
                prim_keys.append(f"{'het' if het else 'hom'}|{key}")
                prim_p.append(out["p_exact"])
    adj = holm(prim_p)
    for k_, ap_ in zip(prim_keys, adj):
        res["paired"][k_]["p_holm_primary4"] = ap_

    print("\n== 1/2. paired vs plurality (SC): diff in points = method minus SC; margin +-%.1f pp" % a.margin)
    print(f"{'pool|method':14} {'n':>4} {'b/c':>7} {'diff':>6} {'p_exact':>8} {'p_mid':>7} {'boot95':>14} {'wald95':>14} {'equiv':>5} {'MDE80':>6} {'Holm4':>7}")
    for k_, v in res["paired"].items():
        if not v.get("n"):
            continue
        f = lambda x: "--" if x is None else f"{x:.3f}"  # noqa: E731
        mde_s = "--" if v["mde80_pp"] is None else "%.1f" % v["mde80_pp"]
        print(f"{k_:14} {v['n']:>4} {str(v['b'])+'/'+str(v['c']):>7} {v['diff_pp']:+6.2f} {f(v['p_exact']):>8} {f(v['p_mid']):>7} "
              f"{fmt_ci(v['boot_ci95_pp']):>14} {fmt_ci(v['wald_ci95_pp']):>14} {str(v['equivalent_within_margin']):>5} "
              f"{mde_s:>6} {f(v.get('p_holm_primary4')):>7}")

    print("\n== per-track OR-Select vs SC")
    res["per_track"] = {}
    for tr in sorted({r["track"] for r in recs}):
        v = paired([r for r in recs if r["track"] == tr], "ors", "sc", a.boot // 5, a.margin, rng)
        res["per_track"][tr] = v
        if v.get("n"):
            print(f"{tr:22} n={v['n']:>3} b/c={v['b']}/{v['c']} diff={v['diff_pp']:+.1f} p={v['p_exact'] if v['p_exact'] is None else round(v['p_exact'],3)} boot95={fmt_ci(v['boot_ci95_pp'])}")

    print("\n== 3. heterogeneity of OR-Select vs SC across tracks (Monte Carlo conditional Q)")
    res["heterogeneity"] = {}
    for het in (False, True):
        h = heterogeneity([r for r in recs if r["het"] == het], "ors", "sc", a.sims, rng)
        res["heterogeneity"]["het" if het else "hom"] = h
        print("het" if het else "hom", {k_: (round(v, 3) if isinstance(v, float) else v) for k_, v in h.items() if k_ != "per_track"}, h.get("per_track", ""))

    print("\n== 4. Cochran's Q over SC, OR-Select, Copeland, Rule H (same problems)")
    res["cochran"] = {}
    for het in (False, True):
        c = cochran_q([r for r in recs if r["het"] == het], ["sc", "ors", "cop", "hyb"])
        res["cochran"]["het" if het else "hom"] = c
        print("het" if het else "hom", {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in c.items()})

    print("\n== 5. recovery (floor=mean candidate acc, oracle=any correct) with bootstrap CI")
    res["recovery"] = {}
    for het in (False, True):
        rc = recovery([r for r in recs if r["het"] == het and r["ors"] is not None], a.boot // 2, rng)
        res["recovery"]["het" if het else "hom"] = rc
        print("het" if het else "hom", rc)

    print("\n== 7. model validation: within-track overdispersion of #correct candidates")
    res["overdispersion"] = {}
    for het in (False, True):
        o = overdispersion([r for r in recs if r["het"] == het], a.boot // 5, a.sims // 5, rng)
        res["overdispersion"]["het" if het else "hom"] = o
        print("het" if het else "hom", {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in o.items()})

    hom = [r for r in recs if not r["het"]]
    print("\n== 8. distribution-free break-even (N=3 homogeneous pools): A(q)/B(q) = n2/n1")
    eb = empirical_breakeven(hom, a.boot, rng)
    rho = res["overdispersion"]["hom"].get("rho")
    if eb and rho and 0 < rho < 1:
        kappa = (1 - rho) / rho  # Beta(alpha,beta) with ICC rho = 1/(kappa+1)
        r_beta = (kappa * eb["pbar"] + 1) / (kappa * (1 - eb["pbar"]) + 1)  # E[p^2(1-p)]/E[p(1-p)^2] = (alpha+1)/(beta+1)
        eb.update({"kappa_from_icc": kappa, "ratio_beta": r_beta, "q_star_beta_icc": q_from_ratio(r_beta)})
    res["breakeven"] = eb
    print({k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in eb.items()})

    print("\n== 8b. profile break-even (any wrong-answer pattern) and worst case over judge-error dependence")
    pb = profile_breakeven(hom, a.boot // 5, rng)
    res["profile_breakeven"] = pb
    het = [r for r in recs if r["het"]]
    print("\n== 8c. profile break-even of the six-candidate heterogeneous pools (independent comparisons)")
    res["profile_breakeven_het"] = profile_breakeven(het, a.boot // 5, random.Random(a.seed + 1), n_cand=6)  # own stream: earlier numbers keep their draws
    print({k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in res["profile_breakeven_het"].items() if k_ != "counts"})
    res["paid_judges"] = paid_judge_prediction(hom, a.outputs, ROOT / "manuscript")
    print("paid judges (prediction on the problems each judged):", res["paid_judges"])
    print({k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in pb.items()})

    print("\n== 6. RewardBench (stratified bootstrap interval of the mean of category means)")
    rb = rewardbench(a.outputs, 10000, rng)
    res["rewardbench"] = rb
    print({k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in rb.items()})

    dest = ROOT / "outputs" / "stat_robustness.json"
    dest.write_text(json.dumps(res, indent=1, default=str))
    write_macros(res, ROOT / "manuscript" / "Robust_data.tex", a.margin)
    print("\nwrote", dest, "and manuscript/Robust_data.tex")


if __name__ == "__main__":
    main()
