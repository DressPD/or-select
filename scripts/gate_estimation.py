"""Estimation error of the posterior-odds gate's parameters (offline, standard library only).

The gate needs the candidate accuracy p, the collision share s and the judge accuracy q. This script
  (1) estimates p and s from the stored pools as the paper does (judged problems, unextractable answers excluded), with a problem-cluster bootstrap;
  (2) propagates the sampling error to the gate's decision at a vote margin of one, from the exact posterior of the most common
      margin-one answer profile ((2,1) for three candidates, (3,2,1) for six); the closed-form threshold
      log(q/(1-q)) / log(p / ((1-p) s)) needs two classes of size >= 2 and is reported only for the six-candidate profile;
  (3) measures the accuracy lost when the gate uses estimated parameters although the pool follows the model with the point
      estimates (regret), exactly, by enumerating the model with the true law and the gate's decisions with the assumed one.

    python3 scripts/gate_estimation.py     # writes outputs/gate_estimation.json and manuscript/GateEstimation_data.tex
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from math import factorial, log
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bayes_gate as bg  # noqa: E402
import collision_model as cm  # noqa: E402

CLAMP = 0.02  # assumed parameters are kept inside (0.02, 0.98) so that every partition keeps a positive likelihood


def clamp(x: float) -> float:
    return min(max(x, CLAMP), 1 - CLAMP)


def gate_accuracy(n: int, p: float, s: float, q: float, p_assumed: float, s_assumed: float, q_assumed: float, c: float = 0.0) -> float:
    """Exact accuracy of the posterior-odds gate when the pool follows (p, s), the judge has accuracy q, and the gate decides with
    the assumed (p, s, q). With the assumed values equal to the true ones this is bayes_gate.gate."""
    pa, sa = clamp(p_assumed), clamp(s_assumed)
    acc = 0.0
    for k in range(n + 1):
        for a in range(n - k + 1):
            u = n - k - a
            pr = factorial(n) / (factorial(k) * factorial(a) * factorial(u)) * p**k * ((1 - p) * s) ** a * ((1 - p) * (1 - s)) ** u
            if pr == 0:
                continue
            classes = cm._classes(k, a, u)
            if len(classes) == 1:
                acc += pr * (classes[0][0] == "C")
                continue
            pis, _ = bg.posteriors(tuple(sz for _, sz in classes), pa, sa)
            for i, wi in bg._firsts(pis):
                rest = [j for j in range(len(classes)) if j != i]
                for j, wj in bg._firsts([pis[r] for r in rest]):
                    jj = rest[j]
                    w = wi * wj
                    if q_assumed * pis[jj] - (1 - q_assumed) * pis[i] > c:
                        one = (classes[i][0] == "C") != (classes[jj][0] == "C")
                        acc += pr * w * (q if one else 0.0)
                    else:
                        acc += pr * w * (classes[i][0] == "C")
    return acc


def load_pools(outdir: Path) -> list[dict]:
    """Per problem: valid candidates n, wrong candidates w, wrong candidates sharing a wrong answer ws, and the bootstrap cluster.
    Same population and definitions as collision_model.replay: problems with stored judgments, unextractable answers excluded."""
    import judge_threshold_theory as th
    import stat_robustness as sr
    from hybrid_rule import TRACKS

    blocks, _ = sr.mmlu_blocks(ROOT / "data")
    rows = []
    for label, fname, kind, het in TRACKS:
        path = outdir / fname
        if not path.exists():
            continue
        for idx, row in enumerate(json.loads(path.read_text())["results"]):
            if "error" in row or row.get("judge_version") != "short-answer" or not row.get("judgments"):
                continue
            ans = [th.EXTRACT[kind](c["text"]) for c in row["candidates"]]
            ok = [bool(th.CORRECT[kind](a, row["ground_truth"])) for a in ans]
            valid = [i for i in range(len(ans)) if ans[i] is not None] or list(range(len(ans)))
            wrong = [i for i in valid if not ok[i]]
            shared = [i for i in wrong if sum(1 for j in wrong if str(ans[j]) == str(ans[i])) >= 2]
            cluster = f"{label}|{blocks[row['query']]}" if label == "MMLU-Pro" and row["query"] in blocks else f"{label}|{idx}"
            rows.append({"het": het, "N": len(ans), "n": len(valid), "w": len(wrong), "ws": len(shared), "cluster": cluster})
    return rows


def estimates(rows: list[dict]) -> tuple[float, float]:
    """(p, s) as in the paper: p = 1 - wrong / valid, s = wrong candidates that repeat another wrong answer / wrong."""
    wrong = sum(r["w"] for r in rows)
    return 1 - wrong / sum(r["n"] for r in rows), (sum(r["ws"] for r in rows) / wrong if wrong else 0.0)


def pct(vals: list[float], lo: float, hi: float) -> tuple[float, float]:
    v = sorted(vals)
    return v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]


def main() -> None:
    recs = load_pools(ROOT / "outputs")
    out: dict = {}
    macros: list[str] = []
    qs = (0.8, 0.9, 0.95)
    for n, het, tag in ((3, False, "Hom"), (6, True, "Het")):
        rows = [r for r in recs if r["het"] == het and r["N"] == n]
        p_hat, s_hat = estimates(rows)
        groups: dict = defaultdict(list)
        for r in rows:
            groups[r["cluster"]].append(r)
        gl = list(groups.values())
        rng = random.Random(20260103 + n)
        draws = []
        for _ in range(1000):
            sample = [r for g in rng.choices(gl, k=len(gl)) for r in g]
            draws.append(estimates(sample))
        info: dict = {"n": len(rows), "p": p_hat, "s": s_hat,
                      "p_ci95": pct([d[0] for d in draws], 0.025, 0.975), "s_ci95": pct([d[1] for d in draws], 0.025, 0.975)}
        lam = lambda p, s: p / ((1 - p) * s) if 0 < p < 1 and s > 0 else float("inf")  # noqa: E731
        info["lambda"] = lam(p_hat, s_hat)
        info["lambda_ci95"] = pct([lam(*d) for d in draws], 0.025, 0.975)
        info["threshold_by_q"] = {}
        info["regret_by_q"] = {}
        info["margin_one_profile"] = probe = (2, 1) if n == 3 else (3, 2, 1)
        pis0, _ = bg.posteriors(probe, clamp(p_hat), clamp(s_hat))
        info["margin_one_exact_odds"], info["margin_one_formula_odds"] = pis0[0] / pis0[1], lam(p_hat, s_hat) ** (probe[0] - probe[1])
        info["acts_at_margin_one"] = {}
        for q in qs:
            def acts(pa, sa, q=q):
                pi, _ = bg.posteriors(probe, clamp(pa), clamp(sa))
                return q * pi[1] - (1 - q) * pi[0] > 0
            info["acts_at_margin_one"][q] = {"point": acts(p_hat, s_hat), "share_of_resamples": sum(acts(*d) for d in draws) / len(draws)}
            thr = [bg.margin_threshold(clamp(d[0]), clamp(d[1]), q) for d in draws]
            base = gate_accuracy(n, p_hat, s_hat, q, p_hat, s_hat, q)
            plural = cm.evaluate(n, p_hat, s_hat, q, None)[0]
            regrets = [base - gate_accuracy(n, p_hat, s_hat, q, d[0], d[1], q) for d in draws]
            below_plurality = sum(1 for d in draws if gate_accuracy(n, p_hat, s_hat, q, d[0], d[1], q) < plural - 1e-12) / len(draws)
            info["threshold_by_q"][q] = {"point": bg.margin_threshold(p_hat, s_hat, q), "ci95": pct(thr, 0.025, 0.975)}
            info["regret_by_q"][q] = {"gate_gain_over_plurality_pp": 100 * (base - plural), "mean_regret_pp": 100 * sum(regrets) / len(regrets),
                                      "p95_regret_pp": 100 * pct(regrets, 0.0, 0.95)[1], "max_regret_pp": 100 * max(regrets),
                                      "share_below_plurality": below_plurality}
        out[tag] = info
        print(tag, json.dumps(info, indent=1, default=str)[:1800])
        macros += [f"\\def\\Ge{tag}Odds{{{info['margin_one_exact_odds']:.1f}}}", f"\\def\\Ge{tag}Lambda{{{info['margin_one_formula_odds']:.1f}}}",
                   f"\\def\\Ge{tag}N{{{len(rows)}}}", f"\\def\\Ge{tag}P{{{p_hat:.2f}}}", f"\\def\\Ge{tag}S{{{s_hat:.2f}}}",
                   f"\\def\\Ge{tag}PLo{{{info['p_ci95'][0]:.2f}}}", f"\\def\\Ge{tag}PHi{{{info['p_ci95'][1]:.2f}}}",
                   f"\\def\\Ge{tag}SLo{{{info['s_ci95'][0]:.2f}}}", f"\\def\\Ge{tag}SHi{{{info['s_ci95'][1]:.2f}}}"]
        for q, tq in ((0.9, "Nine"), (0.95, "NineFive")):
            r = info["regret_by_q"][q]
            a = info["acts_at_margin_one"][q]
            macros += [f"\\def\\Ge{tag}Acts{tq}{{{100 * a['share_of_resamples']:.0f}}}", f"\\def\\Ge{tag}ActsPoint{tq}{{{'yes' if a['point'] else 'no'}}}"]
            if n == 6:  # the closed form is valid for the profile (3,2,1) only
                t = info["threshold_by_q"][q]
                macros += [f"\\def\\Ge{tag}Thr{tq}{{{t['point']:.2f}}}", f"\\def\\Ge{tag}Thr{tq}Lo{{{t['ci95'][0]:.2f}}}", f"\\def\\Ge{tag}Thr{tq}Hi{{{t['ci95'][1]:.2f}}}"]
            macros += [f"\\def\\Ge{tag}Gain{tq}{{{r['gate_gain_over_plurality_pp']:.2f}}}", f"\\def\\Ge{tag}Mean{tq}{{{r['mean_regret_pp']:.3f}}}",
                       f"\\def\\Ge{tag}Pnf{tq}{{{r['p95_regret_pp']:.3f}}}", f"\\def\\Ge{tag}Below{tq}{{{100 * r['share_below_plurality']:.1f}}}"]
    # regret from a misjudged parameter, N = 3 at the homogeneous point estimate, one parameter at a time
    p0, s0 = out["Hom"]["p"], out["Hom"]["s"]
    table = []
    for q in (0.9, 0.95):
        base = gate_accuracy(3, p0, s0, q, p0, s0, q)
        for label, kind, deltas in (("$p$ (step 0.05)", "p", (-0.10, -0.05, 0.05, 0.10)), ("$s$ (step 0.1)", "s", (-0.2, -0.1, 0.1, 0.2)), ("$q$ (step 0.05)", "q", (-0.1, -0.05, 0.05, 0.1))):
            cells = []
            for d in deltas:
                pa, sa, qa = p0 + (d if kind == "p" else 0), s0 + (d if kind == "s" else 0), q + (d if kind == "q" else 0)
                qa = min(max(qa, 0.5), 0.999)
                cells.append(f"{100 * (base - gate_accuracy(3, p0, s0, q, pa, sa, qa)):.3f}")
            table.append(f"{q:.2f} & {label} & " + " & ".join(cells) + " \\\\")
    out["one_parameter_regret_pp_N3"] = table
    for q, tag in ((0.9, "Nine"), (0.95, "NineFive")):
        base = gate_accuracy(3, p0, s0, q, p0, s0, q)
        over = 100 * (base - gate_accuracy(3, p0, s0, q, p0, s0, min(q + 0.05, 0.999)))
        out[f"overstated_q_regret_pp_{q}"] = over
        macros.append(f"\\def\\GeOverQ{tag}{{{over:.2f}}}")
    macros.append("\\def\\GeRows{" + "\n".join(table) + "}")
    (ROOT / "outputs" / "gate_estimation.json").write_text(json.dumps(out, indent=1, default=str))
    (ROOT / "manuscript" / "GateEstimation_data.tex").write_text("\n".join(macros) + "\n")
    print("wrote outputs/gate_estimation.json and manuscript/GateEstimation_data.tex")


if __name__ == "__main__":
    main()
