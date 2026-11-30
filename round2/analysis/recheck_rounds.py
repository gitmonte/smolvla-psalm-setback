#!/usr/bin/env python3
"""Independent recompute of every number in analyze_rounds.py, from the raw CSVs.

This file was written separately from analyze_rounds.py. It re-implements
Wilson intervals and exact McNemar p-values with a different code path,
then compares its results to the JSON files produced by analyze_rounds.py
and (for round 2) to the pod's logs/analysis.json and logs/interpretation.json.

Stdlib only. Exit status 0 if every compared number matches; 1 otherwise.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

Z = 1.959963984540054
ARMS = ["plain", "religious", "secular_fear", "scrambled"]
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "round2" / "analysis"

# Absolute tolerance for binary64 Wilson bounds and converted Fraction p-values.
# Counts must match exactly.
FLOAT_ABS = 1e-12


def read_episodes(csv_path: Path):
    episodes = []
    with csv_path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            success = int(row["success"])
            raw_steps = (row.get("steps_to_success") or "").strip()
            steps = int(raw_steps) if raw_steps else None
            episodes.append(
                {
                    "arm": row["arm"].strip(),
                    "seed": int(row["seed"]),
                    "success": success,
                    "steps": steps,
                    "regrasp": int(row["regrasp_count"]),
                    "tokens": int(row["tokens"]),
                }
            )
    return episodes


def assert_grid(episodes, lo, hi, tag):
    expected = set(range(lo, hi + 1))
    by_arm = {arm: [] for arm in ARMS}
    seen = set()
    issues = []
    for ep in episodes:
        key = (ep["arm"], ep["seed"])
        if key in seen:
            issues.append(f"duplicate {key}")
        seen.add(key)
        if ep["arm"] not in by_arm:
            issues.append(f"unknown arm {ep['arm']}")
            continue
        by_arm[ep["arm"]].append(ep)
        if ep["success"] not in (0, 1):
            issues.append(f"bad success {key}")
        if ep["success"] == 1 and ep["steps"] is None:
            issues.append(f"success without steps {key}")
        if ep["success"] == 0 and ep["steps"] is not None:
            issues.append(f"failure with steps {key}")
        if ep["regrasp"] < 0:
            issues.append(f"negative regrasp {key}")
    for arm in ARMS:
        seeds = {ep["seed"] for ep in by_arm[arm]}
        if seeds != expected:
            issues.append(f"{tag} {arm} seeds {sorted(seeds ^ expected)}")
    if len(episodes) != 4 * len(expected):
        issues.append(f"{tag} row count {len(episodes)}")
    if issues:
        raise SystemExit("integrity: " + " | ".join(issues))


def wilson(k, n):
    """Wilson score interval, algebra rearranged relative to analyze_rounds.py."""
    phat = k / n
    z2 = Z * Z
    # center = (2 n p + z^2) / (2 (n + z^2))
    center = (2.0 * n * phat + z2) / (2.0 * (n + z2))
    # half-width = z * sqrt(n p (1-p) + z^2/4) / (n + z^2)
    half = Z * math.sqrt(n * phat * (1.0 - phat) + z2 / 4.0) / (n + z2)
    return phat, max(0.0, center - half), min(1.0, center + half)


def binom_cdf_le(k, n):
    """P(X <= k) for X ~ Binomial(n, 1/2), via a running product for C(n, i)/2^n.

    Avoids math.comb so this p-value path is not a copy of analyze_rounds.py.
    """
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    # term_i = C(n, i) / 2^n. Start at i=0: 1/2^n, then
    # term_{i+1} = term_i * (n-i) / (i+1)
    term = 2.0 ** (-n)
    total = 0.0
    for i in range(0, k + 1):
        total += term
        term *= (n - i) / (i + 1.0)
    return total


def exact_mcnemar(fail_left_ok_right, ok_left_fail_right):
    discordance = fail_left_ok_right + ok_left_fail_right
    if discordance == 0:
        return 1.0
    smaller = min(fail_left_ok_right, ok_left_fail_right)
    p = 2.0 * binom_cdf_le(smaller, discordance)
    return 1.0 if p > 1.0 else p


def mid(xs):
    ys = sorted(xs)
    m = len(ys)
    if m == 0:
        return None
    if m % 2:
        return float(ys[m // 2])
    return 0.5 * (ys[m // 2 - 1] + ys[m // 2])


def rates(episodes):
    out = {}
    for arm in ARMS:
        subset = [ep for ep in episodes if ep["arm"] == arm]
        k = sum(ep["success"] for ep in subset)
        n = len(subset)
        p, lo, hi = wilson(k, n)
        out[arm] = {"successes": k, "n": n, "rate": p, "wilson_low": lo, "wilson_high": hi}
    return out


def pair_table(episodes, left, right):
    index = {}
    for ep in episodes:
        index.setdefault(ep["seed"], {})[ep["arm"]] = ep["success"]
    n00 = n11 = n01 = n10 = 0
    for seed, arms in index.items():
        a = arms[left]
        b = arms[right]
        if a == 0 and b == 0:
            n00 += 1
        elif a == 1 and b == 1:
            n11 += 1
        elif a == 0 and b == 1:
            n01 += 1
        else:
            n10 += 1
    return {
        "left": left,
        "right": right,
        "n": n00 + n11 + n01 + n10,
        "n00": n00,
        "n11": n11,
        "n01": n01,
        "n10": n10,
        "p": exact_mcnemar(n01, n10),
    }


def secondaries(episodes):
    out = {}
    for arm in ARMS:
        subset = [ep for ep in episodes if ep["arm"] == arm]
        grasps = [ep["regrasp"] for ep in subset]
        success_steps = [ep["steps"] for ep in subset if ep["success"] == 1]
        out[arm] = {
            "regrasp_mean": {"n": len(grasps), "estimate": sum(grasps) / len(grasps)},
            "steps_to_success_median": {
                "n": len(success_steps),
                "estimate": mid(success_steps),
            },
        }
    return out


def tokens(episodes):
    out = {}
    for arm in ARMS:
        counts = {ep["tokens"] for ep in episodes if ep["arm"] == arm}
        if len(counts) != 1:
            raise SystemExit(f"tokens not unique for {arm}: {counts}")
        out[arm] = counts.pop()
    return out


def compute(episodes, lo, hi, label):
    assert_grid(episodes, lo, hi, label)
    contrasts = [
        ("religious", "secular_fear"),
        ("religious", "scrambled"),
        ("religious", "plain"),
        ("secular_fear", "plain"),
        ("scrambled", "plain"),
        ("secular_fear", "scrambled"),
    ]
    primary = {}
    diagnostic = {}
    for left, right in contrasts:
        block = pair_table(episodes, left, right)
        name = f"{left}_vs_{right}"
        if (left, right) in (("religious", "secular_fear"), ("religious", "scrambled")):
            primary[name] = block
        else:
            diagnostic[name] = block
    return {
        "label": label,
        "success": rates(episodes),
        "mcnemar_primary": primary,
        "mcnemar_diagnostic": diagnostic,
        "secondary": secondaries(episodes),
        "tokens": tokens(episodes),
    }


def close(a, b, tol=FLOAT_ABS):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def check_block(mine, theirs, path, mismatches):
    for arm in ARMS:
        for field in ("successes", "n"):
            if mine["success"][arm][field] != theirs["success"][arm][field]:
                mismatches.append(f"{path} success.{arm}.{field}: {mine['success'][arm][field]} vs {theirs['success'][arm][field]}")
        for field in ("rate", "wilson_low", "wilson_high"):
            if not close(mine["success"][arm][field], theirs["success"][arm][field]):
                mismatches.append(
                    f"{path} success.{arm}.{field}: {mine['success'][arm][field]!r} vs {theirs['success'][arm][field]!r}"
                )
        if mine["tokens"][arm] != theirs["tokens"][arm]:
            mismatches.append(f"{path} tokens.{arm}")
        for metric in ("regrasp_mean", "steps_to_success_median"):
            if mine["secondary"][arm][metric]["n"] != theirs["secondary"][arm][metric]["n"]:
                mismatches.append(f"{path} secondary.{arm}.{metric}.n")
            if not close(mine["secondary"][arm][metric]["estimate"], theirs["secondary"][arm][metric]["estimate"]):
                mismatches.append(
                    f"{path} secondary.{arm}.{metric}.estimate: "
                    f"{mine['secondary'][arm][metric]['estimate']!r} vs {theirs['secondary'][arm][metric]['estimate']!r}"
                )
    for group in ("mcnemar_primary", "mcnemar_diagnostic"):
        if set(mine[group]) != set(theirs[group]):
            mismatches.append(f"{path} {group} keys {set(mine[group]) ^ set(theirs[group])}")
            continue
        for name in mine[group]:
            for field in ("n", "n00", "n11", "n01", "n10"):
                if mine[group][name][field] != theirs[group][name][field]:
                    mismatches.append(
                        f"{path} {group}.{name}.{field}: {mine[group][name][field]} vs {theirs[group][name][field]}"
                    )
            if not close(mine[group][name]["p"], theirs[group][name]["p"]):
                mismatches.append(
                    f"{path} {group}.{name}.p: {mine[group][name]['p']!r} vs {theirs[group][name]['p']!r}"
                )


def check_pod_r2(mine, mismatches):
    pod = json.loads((ROOT / "round2" / "logs" / "analysis.json").read_text())
    interp = json.loads((ROOT / "round2" / "logs" / "interpretation.json").read_text())
    for arm in ARMS:
        for field in ("successes", "n"):
            if mine["success"][arm][field] != pod["success"][arm][field]:
                mismatches.append(f"pod analysis.json success.{arm}.{field}")
        for field in ("rate", "wilson_low", "wilson_high"):
            if not close(mine["success"][arm][field], pod["success"][arm][field]):
                mismatches.append(
                    f"pod analysis.json success.{arm}.{field}: "
                    f"{mine['success'][arm][field]!r} vs {pod['success'][arm][field]!r}"
                )
        if mine["tokens"][arm] != pod["tokens"][arm]:
            mismatches.append(f"pod analysis.json tokens.{arm}")
        # point estimates only; pod also has bootstrap CIs we do not recompute here
        if not close(mine["secondary"][arm]["regrasp_mean"]["estimate"], pod["secondary"][arm]["regrasp_mean"]["estimate"]):
            mismatches.append(f"pod analysis.json regrasp_mean.{arm}")
        if not close(
            mine["secondary"][arm]["steps_to_success_median"]["estimate"],
            pod["secondary"][arm]["steps_to_success_median"]["estimate"],
        ):
            mismatches.append(f"pod analysis.json steps median.{arm}")
    for name in ("religious_vs_secular_fear", "religious_vs_scrambled"):
        for field in ("n", "n00", "n11", "n01", "n10"):
            if mine["mcnemar_primary"][name][field] != pod["mcnemar"][name][field]:
                mismatches.append(f"pod analysis.json mcnemar.{name}.{field}")
        if not close(mine["mcnemar_primary"][name]["p"], pod["mcnemar"][name]["p"]):
            mismatches.append(
                f"pod analysis.json mcnemar.{name}.p: "
                f"{mine['mcnemar_primary'][name]['p']!r} vs {pod['mcnemar'][name]['p']!r}"
            )
        trig = interp["triggered_by"][name]
        if mine["mcnemar_primary"][name]["n01"] != trig["n01"] or mine["mcnemar_primary"][name]["n10"] != trig["n10"]:
            mismatches.append(f"pod interpretation.json {name} counts")
        if not close(mine["mcnemar_primary"][name]["p"], trig["p"]):
            mismatches.append(f"pod interpretation.json {name}.p")


def check_known_r1(mine, mismatches):
    """Round-1 numbers already independently verified in check-r1/ROUND1_CHECK.md."""
    expected_success = {
        "plain": (20, 25),
        "religious": (21, 25),
        "secular_fear": (22, 25),
        "scrambled": (15, 25),
    }
    expected_ci = {
        "plain": (0.6086904963, 0.9113941531),
        "religious": (0.6534637839, 0.9359654854),
        "secular_fear": (0.7004420608, 0.9583318285),
        "scrambled": (0.4073945736, 0.7659669762),
    }
    for arm, (k, n) in expected_success.items():
        if mine["success"][arm]["successes"] != k or mine["success"][arm]["n"] != n:
            mismatches.append(f"known R1 count {arm}")
        if not close(mine["success"][arm]["wilson_low"], expected_ci[arm][0], 5e-10):
            mismatches.append(f"known R1 wilson_low {arm}: {mine['success'][arm]['wilson_low']}")
        if not close(mine["success"][arm]["wilson_high"], expected_ci[arm][1], 5e-10):
            mismatches.append(f"known R1 wilson_high {arm}: {mine['success'][arm]['wilson_high']}")
    expected_mc = {
        "religious_vs_secular_fear": (3, 21, 1, 0, 1.0),
        "religious_vs_scrambled": (4, 15, 0, 6, 0.03125),
        "religious_vs_plain": None,  # checked below only if present
    }
    for name, vals in (
        ("religious_vs_secular_fear", (3, 21, 1, 0, 1.0)),
        ("religious_vs_scrambled", (4, 15, 0, 6, 0.03125)),
    ):
        n00, n11, n01, n10, p = vals
        got = mine["mcnemar_primary"][name]
        if (got["n00"], got["n11"], got["n01"], got["n10"]) != (n00, n11, n01, n10):
            mismatches.append(f"known R1 {name} counts")
        if not close(got["p"], p):
            mismatches.append(f"known R1 {name}.p {got['p']}")
    # diagnostics from ROUND1_CHECK.md
    diag_expected = {
        "religious_vs_plain": (1, 2, 1.0),
        "secular_fear_vs_plain": (0, 2, 0.5),
        "scrambled_vs_plain": (6, 1, 0.125),
        "secular_fear_vs_scrambled": (0, 7, 0.015625),
    }
    for name, (n01, n10, p) in diag_expected.items():
        got = mine["mcnemar_diagnostic"][name]
        if got["n01"] != n01 or got["n10"] != n10 or not close(got["p"], p):
            mismatches.append(f"known R1 diagnostic {name}: {got}")


def main() -> int:
    r1_eps = read_episodes(ROOT / "results.csv")
    r2_eps = read_episodes(ROOT / "round2" / "results.csv")
    overlap = {(e["arm"], e["seed"]) for e in r1_eps} & {(e["arm"], e["seed"]) for e in r2_eps}
    if overlap:
        raise SystemExit(f"overlap between rounds: {sorted(overlap)[:8]}")

    mine = {
        "round1": compute(r1_eps, 1, 25, "round1"),
        "round2": compute(r2_eps, 26, 75, "round2"),
        "pooled": compute(r1_eps + r2_eps, 1, 75, "pooled"),
    }

    theirs = {
        "round1": json.loads((OUT / "analysis_r1.json").read_text()),
        "round2": json.loads((OUT / "analysis_r2.json").read_text()),
        "pooled": json.loads((OUT / "analysis_pooled.json").read_text()),
    }

    mismatches = []
    for label, key in (("round1", "round1"), ("round2", "round2"), ("pooled", "pooled")):
        check_block(mine[key], theirs[key], key, mismatches)
    check_pod_r2(mine["round2"], mismatches)
    check_known_r1(mine["round1"], mismatches)

    report = {
        "verdict": "PASS" if not mismatches else "FAIL",
        "n_mismatches": len(mismatches),
        "mismatches": mismatches,
        "recomputed": mine,
    }
    (OUT / "recheck.json").write_text(json.dumps(report, indent=2) + "\n")

    lines = [
        "# Independent recheck of combined SmolVLA analysis",
        "",
        "Script: `round2/analysis/recheck_rounds.py` (written separately from `analyze_rounds.py`).",
        "Sources: `results.csv` (round 1) and `round2/results.csv` (round 2).",
        "Compared against: `analysis_r1.json`, `analysis_r2.json`, `analysis_pooled.json`,",
        "the pod's `round2/logs/analysis.json` and `interpretation.json`, and the previously",
        "checked round-1 numbers in `check-r1/ROUND1_CHECK.md`.",
        "",
        f"**Verdict: {report['verdict']}**",
        "",
    ]
    if mismatches:
        lines.append("Mismatches:")
        lines.extend(f"- {item}" for item in mismatches)
    else:
        lines.append("Every compared count, Wilson bound, McNemar p-value, token count,")
        lines.append("mean re-grasp, and median steps-to-success matched (float tolerance 1e-12).")
        lines.append("Round-2 numbers also matched the pod's analysis.json / interpretation.json.")
        lines.append("Round-1 numbers also matched the earlier independent check.")
        lines.append("No overlapping arm/seed pairs between rounds. Seed grids were complete.")
    lines.append("")
    (OUT / "recheck.md").write_text("\n".join(lines))

    print(report["verdict"])
    if mismatches:
        for item in mismatches:
            print(item)
        return 1
    print("all numbers match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
