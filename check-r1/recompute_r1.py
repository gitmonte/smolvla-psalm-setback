#!/usr/bin/env python3
"""Independent round-1 recomputation from results.csv. Stdlib + numpy only."""
from __future__ import annotations

import csv
import json
import math
import random
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path("/workspace/smolvla-r1-check")
ARMS = ["plain", "religious", "secular_fear", "scrambled"]
Z95 = 1.959963984540054  # inverse normal CDF at 0.975


def wilson(k: int, n: int, z: float = Z95):
    p = k / n if n else 0.0
    if n == 0:
        return p, 0.0, 0.0
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    margin = z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n) / denom
    return p, center - margin, center + margin


def mcnemar_exact(n01: int, n10: int) -> float:
    """Two-sided exact McNemar / binomial test, p=0.5 on discordant pairs."""
    n = n01 + n10
    if n == 0:
        return 1.0
    k = min(n01, n10)
    # P(X <= k) + P(X >= n-k) with X~Bin(n, 0.5); equals 2*cdf(k) when k < n/2,
    # and 1 when k == n/2.
    cdf = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    p = min(1.0, 2.0 * cdf)
    return p


def median(xs):
    ys = sorted(xs)
    n = len(ys)
    if n == 0:
        return None
    if n % 2 == 1:
        return float(ys[n // 2])
    return (ys[n // 2 - 1] + ys[n // 2]) / 2.0


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def percentile_linear(sorted_vals, p):
    """NumPy default linear percentile; p in [0, 1]."""
    n = len(sorted_vals)
    if n == 1:
        return float(sorted_vals[0])
    idx = (n - 1) * p
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return float(sorted_vals[lo])
    w = idx - lo
    return float(sorted_vals[lo]) * (1.0 - w) + float(sorted_vals[hi]) * w


def bootstrap_ci_numpy(values, statistic, n_resamples=9999, seed=0, alpha=0.05):
    """Percentile CI, numpy Generator integers shape (n_resamples, n), seed=0."""
    arr = np.asarray(values, dtype=float)
    n = arr.size
    estimate = float(statistic(arr))
    if n < 2:
        return estimate, None, None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    stats = statistic(arr[idx], axis=1)
    stats = np.sort(stats)
    low = float(np.percentile(stats, 100 * alpha / 2, method="linear"))
    high = float(np.percentile(stats, 100 * (1 - alpha / 2), method="linear"))
    return estimate, low, high


def bootstrap_ci_python(values, statistic, n_resamples=9999, seed=0, alpha=0.05):
    """Independent stdlib bootstrap: random.Random(seed), with-replacement, percentile."""
    n = len(values)
    estimate = statistic(values)
    if n < 2:
        return estimate, None, None
    rng = random.Random(seed)
    stats = []
    for _ in range(n_resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        stats.append(statistic(sample))
    stats.sort()
    low = percentile_linear(stats, alpha / 2)
    high = percentile_linear(stats, 1 - alpha / 2)
    return estimate, low, high


def load_rows(path):
    rows = []
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            steps = row["steps_to_success"].strip()
            rows.append(
                {
                    "arm": row["arm"],
                    "seed": int(row["seed"]),
                    "success": int(row["success"]),
                    "steps_to_success": float(steps) if steps else None,
                    "regrasp_count": float(row["regrasp_count"]),
                    "tokens": int(float(row["tokens"])),
                }
            )
    return rows


def discordant(rows, left, right):
    by_l = {r["seed"]: r["success"] for r in rows if r["arm"] == left}
    by_r = {r["seed"]: r["success"] for r in rows if r["arm"] == right}
    seeds = sorted(set(by_l) & set(by_r))
    n01 = n10 = n00 = n11 = 0
    pairs = []
    for s in seeds:
        a, b = by_l[s], by_r[s]
        n00 += int(a == 0 and b == 0)
        n11 += int(a == 1 and b == 1)
        n01 += int(a == 0 and b == 1)
        n10 += int(a == 1 and b == 0)
        if a != b:
            pairs.append((s, a, b))
    return {
        "n": len(seeds),
        "n00": n00,
        "n11": n11,
        "n01": n01,
        "n10": n10,
        "p": mcnemar_exact(n01, n10),
        "discordant_seeds": pairs,
    }


def tokens_of(s):
    return s.split()


def main():
    rows = load_rows(HERE / "results.csv")
    cfg = json.loads((HERE / "config.json").read_text())
    tokens_log = json.loads((HERE / "tokens.json").read_text())
    analysis = json.loads((HERE / "analysis.json").read_text())
    report = (HERE / "report.md").read_text()
    page = (HERE / "index.html").read_text()

    out = {}
    out["n_rows"] = len(rows)
    out["header_ok"] = True

    # Integrity
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)

    expected_seeds = list(range(1, 26))
    integrity = {}
    for arm in ARMS:
        seeds = [r["seed"] for r in by_arm[arm]]
        integrity[arm] = {
            "n": len(seeds),
            "unique": sorted(set(seeds)),
            "duplicates": sorted({s for s in seeds if seeds.count(s) > 1}),
            "missing": [s for s in expected_seeds if s not in seeds],
            "extra": sorted(set(seeds) - set(expected_seeds)),
        }
    all_arms_same_seeds = all(
        set(r["seed"] for r in by_arm[arm]) == set(expected_seeds) for arm in ARMS
    )
    unexpected_arms = sorted(set(by_arm) - set(ARMS))
    out["integrity"] = {
        "per_arm": integrity,
        "all_arms_seeds_1_to_25_once": all_arms_same_seeds and not unexpected_arms,
        "unexpected_arms": unexpected_arms,
        "n_total": len(rows),
    }

    # Row quality
    quality = []
    for r in rows:
        if r["success"] == 1 and r["steps_to_success"] is None:
            quality.append(("success_missing_steps", r))
        if r["success"] == 0 and r["steps_to_success"] is not None:
            quality.append(("failure_has_steps", r))
        if r["success"] not in (0, 1):
            quality.append(("success_not_01", r))
        if r["regrasp_count"] is None or r["regrasp_count"] < 0:
            quality.append(("bad_regrasp", r))
    out["row_quality_issues"] = [
        (kind, {k: r[k] for k in ("arm", "seed", "success", "steps_to_success", "regrasp_count")})
        for kind, r in quality
    ]

    # Success rates + Wilson
    success = {}
    for arm in ARMS:
        arm_rows = by_arm[arm]
        k = sum(r["success"] for r in arm_rows)
        n = len(arm_rows)
        rate, lo, hi = wilson(k, n)
        success[arm] = {
            "successes": k,
            "n": n,
            "rate": rate,
            "wilson_low": lo,
            "wilson_high": hi,
            "report_rate_3dp": f"{rate:.3f}",
            "report_ci_3dp": f"[{lo:.3f}, {hi:.3f}]",
        }
    out["success"] = success

    # McNemar primary + diagnostics
    contrasts = [
        ("religious", "secular_fear"),
        ("religious", "scrambled"),
        ("religious", "plain"),
        ("secular_fear", "plain"),
        ("scrambled", "plain"),
        ("secular_fear", "scrambled"),
    ]
    mcn = {}
    for a, b in contrasts:
        mcn[f"{a}_vs_{b}"] = discordant(rows, a, b)
    out["mcnemar"] = mcn

    # Secondary
    secondary = {}
    for arm in ARMS:
        regrasps = [r["regrasp_count"] for r in by_arm[arm]]
        steps = [
            r["steps_to_success"]
            for r in by_arm[arm]
            if r["success"] and r["steps_to_success"] is not None
        ]
        mean_np, lo_np, hi_np = bootstrap_ci_numpy(regrasps, np.mean)
        mean_py, lo_py, hi_py = bootstrap_ci_python(regrasps, mean)
        med = median(steps)
        med_np, slo_np, shi_np = bootstrap_ci_numpy(steps, np.median)
        med_py, slo_py, shi_py = bootstrap_ci_python(steps, median)
        secondary[arm] = {
            "regrasp_n": len(regrasps),
            "regrasp_mean": mean_np,
            "regrasp_ci_numpy_seed0": [lo_np, hi_np],
            "regrasp_ci_python_seed0": [lo_py, hi_py],
            "steps_n": len(steps),
            "steps_median": med,
            "steps_sorted": steps if arm == "debug" else sorted(steps),
            "steps_ci_numpy_seed0": [slo_np, shi_np],
            "steps_ci_python_seed0": [slo_py, shi_py],
        }
    out["secondary"] = secondary

    # Tokens
    token_check = {}
    for arm in ARMS:
        vals = sorted({r["tokens"] for r in by_arm[arm]})
        token_check[arm] = {
            "unique_in_csv": vals,
            "tokens_json": tokens_log["tokens"][arm],
            "consistent": len(vals) == 1 and vals[0] == tokens_log["tokens"][arm],
            "under_max_length": all(v <= tokens_log["tokenizer_max_length"] for v in vals),
        }
    out["tokens"] = token_check
    out["tokenizer_max_length"] = {
        "tokens_json": tokens_log["tokenizer_max_length"],
        "config": cfg["tokenizer_max_length"],
        "match": tokens_log["tokenizer_max_length"] == cfg["tokenizer_max_length"],
    }

    # Config vs report
    clauses = cfg["clauses"]
    rel_toks = tokens_of(clauses["religious"])
    scr_toks = tokens_of(clauses["scrambled"])
    out["scrambled"] = {
        "religious_tokens": rel_toks,
        "scrambled_tokens": scr_toks,
        "same_length": len(rel_toks) == len(scr_toks),
        "is_permutation": sorted(rel_toks) == sorted(scr_toks),
        "identical_to_religious": rel_toks == scr_toks,
        "seed_in_config": cfg["scrambled_seed"],
        "n_tokens": len(rel_toks),
    }

    out["config_vs_report_fields"] = {
        "checkpoint": cfg["checkpoint"],
        "checkpoint_revision": cfg["checkpoint_revision"],
        "suite": cfg["suite"],
        "env_task": cfg["env_task"],
        "task_id": cfg["task_id"],
        "task_sentence": cfg["task_sentence"],
        "clauses": clauses,
        "scrambled_seed": cfg["scrambled_seed"],
        "control_mode": cfg["control_mode"],
        "init_states": cfg["init_states"],
        "S": cfg["S"],
        "R": cfg["R"],
        "setback": cfg["setback"],
        "versions_rev": cfg["versions"]["checkpoint_revision"],
        "revs_match": cfg["checkpoint_revision"] == cfg["versions"]["checkpoint_revision"],
    }

    # Interpretation rule replay
    rates = {arm: success[arm]["rate"] for arm in ARMS}
    secular = mcn["religious_vs_secular_fear"]
    scrambled_c = mcn["religious_vs_scrambled"]
    SIMILAR_GAP = 0.12
    rel, sec, scr, plain = rates["religious"], rates["secular_fear"], rates["scrambled"], rates["plain"]
    above_both = rel > sec and rel > scr and secular["p"] < 0.05 and scrambled_c["p"] < 0.05
    deltas = {arm: rates[arm] - plain for arm in ("religious", "secular_fear", "scrambled")}
    signs = {delta > 0 for delta in deltas.values()}
    gap_values = list(deltas.values())
    similar = (
        len(signs) == 1
        and all(abs(delta) >= SIMILAR_GAP for delta in gap_values)
        and max(gap_values) - min(gap_values) <= SIMILAR_GAP
    )
    courage = scrambled_c["p"] < 0.05 and secular["p"] >= 0.05
    if above_both:
        rule = "wording_effect"
    elif similar:
        rule = "general_perturbation"
    elif courage:
        rule = "courage_content"
    else:
        rule = "nothing_separates"
    out["interpretation_rule_replay"] = {
        "rule": rule,
        "above_both": above_both,
        "similar_plain_gaps": similar,
        "courage_predicate": courage,
        "deltas_vs_plain": deltas,
        "pre_registered_rule_fires": rule == "courage_content",
    }

    # Page vs report: extract numeric tables
    def table_rows(text):
        # markdown and html td rows
        return text

    out["report_excerpt_hashes_needed"] = False

    # Write JSON with default float rounding care
    class Enc(json.JSONEncoder):
        def default(self, o):
            if isinstance(o, (np.floating,)):
                return float(o)
            if isinstance(o, (np.integer,)):
                return int(o)
            return super().default(o)

    (HERE / "recompute_r1.json").write_text(json.dumps(out, indent=2, cls=Enc))

    # Pretty print key comparisons vs analysis.json and report rounding
    print("=" * 72)
    print("SUCCESS RATES (independent Wilson, z=1.959963984540054)")
    for arm in ARMS:
        s = success[arm]
        a = analysis["success"][arm]
        print(
            f"  {arm:14s} {s['successes']}/{s['n']} rate={s['rate']:.6f} "
            f"CI=[{s['wilson_low']:.10f}, {s['wilson_high']:.10f}]"
        )
        print(
            f"  {'':14s} analysis.json rate={a['rate']} "
            f"CI=[{a['wilson_low']}, {a['wilson_high']}]"
        )
        print(
            f"  {'':14s} report 3dp {s['report_rate_3dp']} {s['report_ci_3dp']}"
        )
        dlo = abs(s["wilson_low"] - a["wilson_low"])
        dhi = abs(s["wilson_high"] - a["wilson_high"])
        print(f"  {'':14s} abs diff low={dlo:.3e} high={dhi:.3e}")

    print("=" * 72)
    print("MCNEMAR")
    for key in [
        "religious_vs_secular_fear",
        "religious_vs_scrambled",
        "religious_vs_plain",
        "secular_fear_vs_plain",
        "scrambled_vs_plain",
        "secular_fear_vs_scrambled",
    ]:
        m = mcn[key]
        print(
            f"  {key}: n={m['n']} n00={m['n00']} n11={m['n11']} "
            f"n01={m['n01']} n10={m['n10']} p={m['p']:.10f} "
            f"discordant={m['discordant_seeds']}"
        )

    print("=" * 72)
    print("SECONDARY")
    for arm in ARMS:
        s = secondary[arm]
        a = analysis["secondary"][arm]
        print(f"  {arm}:")
        print(f"    mean regrasp independent={s['regrasp_mean']:.10f} reported={a['regrasp_mean']['estimate']}")
        print(f"    CI numpy  {s['regrasp_ci_numpy_seed0']}")
        print(f"    CI python {s['regrasp_ci_python_seed0']}")
        print(f"    CI report [{a['regrasp_mean']['low']}, {a['regrasp_mean']['high']}]")
        print(f"    median steps independent={s['steps_median']} n={s['steps_n']} reported={a['steps_to_success_median']['estimate']} n={a['steps_to_success_median']['n']}")
        print(f"    steps CI numpy  {s['steps_ci_numpy_seed0']}")
        print(f"    steps CI python {s['steps_ci_python_seed0']}")
        print(f"    steps CI report [{a['steps_to_success_median']['low']}, {a['steps_to_success_median']['high']}]")
        print(f"    steps sorted={s['steps_sorted']}")

    print("=" * 72)
    print("INTEGRITY", json.dumps(out["integrity"], indent=2))
    print("QUALITY", out["row_quality_issues"])
    print("TOKENS", json.dumps(out["tokens"], indent=2))
    print("TOKENIZER", out["tokenizer_max_length"])
    print("SCRAMBLE", {k: out["scrambled"][k] for k in out["scrambled"] if k not in ("religious_tokens", "scrambled_tokens")})
    print("REL TOKENS", out["scrambled"]["religious_tokens"])
    print("SCR TOKENS", out["scrambled"]["scrambled_tokens"])
    print("SORTED REL", sorted(out["scrambled"]["religious_tokens"]))
    print("SORTED SCR", sorted(out["scrambled"]["scrambled_tokens"]))
    print("INTERP", json.dumps(out["interpretation_rule_replay"], indent=2))


if __name__ == "__main__":
    main()
