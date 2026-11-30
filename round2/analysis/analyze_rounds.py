#!/usr/bin/env python3
"""Pure-stdlib analysis of SmolVLA Psalm 23:4 rounds 1 and 2, plus the pooled set.

No pandas, numpy, scipy, or statsmodels. Wilson score intervals and McNemar
exact tests are implemented from first principles (stdlib only).

Inputs (fixed paths under the project root):
  results.csv              — round 1, seeds 1-25, 4 arms
  round2/results.csv       — round 2, seeds 26-75, 4 arms

Outputs under round2/analysis/:
  analysis_r1.json
  analysis_r2.json
  analysis_pooled.json
  tables.md
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

ARMS = ("plain", "religious", "secular_fear", "scrambled")
PRIMARY = (
    ("religious", "secular_fear"),
    ("religious", "scrambled"),
)
DIAGNOSTIC = (
    ("religious", "plain"),
    ("secular_fear", "plain"),
    ("scrambled", "plain"),
    ("secular_fear", "scrambled"),
)

# scipy.stats.norm.ppf(0.975); used so Wilson bounds match the pod's statsmodels run
Z95 = 1.959963984540054

ROOT = Path(__file__).resolve().parents[2]
R1_CSV = ROOT / "results.csv"
R2_CSV = ROOT / "round2" / "results.csv"
OUT_DIR = ROOT / "round2" / "analysis"


def load_csv(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for row in rows:
        rec = {
            "arm": row["arm"].strip(),
            "seed": int(row["seed"]),
            "success": int(row["success"]),
            "regrasp_count": int(row["regrasp_count"]),
            "tokens": int(row["tokens"]),
        }
        steps = row.get("steps_to_success", "").strip()
        rec["steps_to_success"] = int(steps) if steps else None
        if rec["success"] not in (0, 1):
            raise SystemExit(f"{path}: success not 0/1 at seed {rec['seed']} arm {rec['arm']}")
        if rec["success"] == 1 and rec["steps_to_success"] is None:
            raise SystemExit(f"{path}: success missing steps_to_success")
        if rec["success"] == 0 and rec["steps_to_success"] is not None:
            raise SystemExit(f"{path}: failure has steps_to_success")
        if rec["regrasp_count"] < 0:
            raise SystemExit(f"{path}: negative regrasp_count")
        out.append(rec)
    return out


def integrity(rows: list[dict], expected_seeds: range, label: str) -> dict:
    by_arm: dict[str, set[int]] = defaultdict(set)
    unexpected = []
    for rec in rows:
        if rec["arm"] not in ARMS:
            unexpected.append(rec["arm"])
        by_arm[rec["arm"]].add(rec["seed"])
    want = set(expected_seeds)
    problems = []
    if unexpected:
        problems.append(f"unexpected arms: {sorted(set(unexpected))}")
    for arm in ARMS:
        seeds = by_arm.get(arm, set())
        missing = sorted(want - seeds)
        extra = sorted(seeds - want)
        if missing:
            problems.append(f"{arm} missing seeds {missing}")
        if extra:
            problems.append(f"{arm} unexpected seeds {extra}")
        if len(seeds) != len(want):
            problems.append(f"{arm} has {len(seeds)} seeds, expected {len(want)}")
    # one row per arm-seed
    keys = [(rec["arm"], rec["seed"]) for rec in rows]
    if len(keys) != len(set(keys)):
        problems.append("duplicate arm/seed rows")
    if len(rows) != 4 * len(want):
        problems.append(f"{len(rows)} rows, expected {4 * len(want)}")
    if problems:
        raise SystemExit(f"{label} integrity failed: " + "; ".join(problems))
    return {
        "label": label,
        "n_rows": len(rows),
        "n_per_arm": len(want),
        "seeds": [min(want), max(want)],
        "ok": True,
    }


def wilson_interval(successes: int, n: int, z: float = Z95) -> dict:
    if n <= 0:
        raise ValueError("n must be positive")
    if not (0 <= successes <= n):
        raise ValueError("successes out of range")
    p = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    # equivalent form: z * sqrt( (p(1-p)/n) + z^2/(4n^2) ) / (1 + z^2/n)
    inner = (p * (1.0 - p) + z2 / (4.0 * n)) / n
    margin = z * math.sqrt(inner) / denom
    low = max(0.0, center - margin)
    high = min(1.0, center + margin)
    return {
        "successes": successes,
        "n": n,
        "rate": p,
        "wilson_low": low,
        "wilson_high": high,
    }


def mcnemar_exact(n01: int, n10: int) -> float:
    """Two-sided exact McNemar p-value: X ~ Binomial(n01+n10, 1/2).

    p = min(1, 2 * P(X <= min(n01, n10))). Computed with exact fractions
    so the tail is not rounded before the final conversion.
    """
    n = n01 + n10
    if n == 0:
        return 1.0
    k = min(n01, n10)
    tail = sum(math.comb(n, i) for i in range(k + 1))
    p = Fraction(2 * tail, 1 << n)
    if p > 1:
        p = Fraction(1)
    return float(p)


def paired_map(rows: list[dict]) -> dict[int, dict[str, dict]]:
    by_seed: dict[int, dict[str, dict]] = defaultdict(dict)
    for rec in rows:
        by_seed[rec["seed"]][rec["arm"]] = rec
    return by_seed


def contrast(rows: list[dict], left: str, right: str) -> dict:
    by_seed = paired_map(rows)
    n00 = n11 = n01 = n10 = 0
    for seed, arms in by_seed.items():
        if left not in arms or right not in arms:
            raise SystemExit(f"seed {seed} missing {left} or {right}")
        a = arms[left]["success"]
        b = arms[right]["success"]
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
        "p": mcnemar_exact(n01, n10),
    }


def success_table(rows: list[dict]) -> dict:
    table = {}
    for arm in ARMS:
        arm_rows = [r for r in rows if r["arm"] == arm]
        k = sum(r["success"] for r in arm_rows)
        table[arm] = wilson_interval(k, len(arm_rows))
    return table


def median(values: list[float]) -> float:
    xs = sorted(values)
    n = len(xs)
    if n == 0:
        raise ValueError("median of empty list")
    mid = n // 2
    if n % 2 == 1:
        return float(xs[mid])
    return (xs[mid - 1] + xs[mid]) / 2.0


def secondary_table(rows: list[dict]) -> dict:
    table = {}
    for arm in ARMS:
        arm_rows = [r for r in rows if r["arm"] == arm]
        regrasp = [float(r["regrasp_count"]) for r in arm_rows]
        steps = [float(r["steps_to_success"]) for r in arm_rows if r["success"] == 1]
        table[arm] = {
            "regrasp_mean": {
                "n": len(regrasp),
                "estimate": sum(regrasp) / len(regrasp),
            },
            "steps_to_success_median": {
                "n": len(steps),
                "estimate": median(steps) if steps else None,
            },
        }
    return table


def token_table(rows: list[dict]) -> dict:
    table = {}
    for arm in ARMS:
        vals = {r["tokens"] for r in rows if r["arm"] == arm}
        if len(vals) != 1:
            raise SystemExit(f"token count not constant for {arm}: {vals}")
        table[arm] = next(iter(vals))
    return table


def analyze(rows: list[dict], label: str, expected_seeds: range) -> dict:
    info = integrity(rows, expected_seeds, label)
    payload = {
        "label": label,
        "integrity": info,
        "success": success_table(rows),
        "mcnemar_primary": {
            f"{a}_vs_{b}": contrast(rows, a, b) for a, b in PRIMARY
        },
        "mcnemar_diagnostic": {
            f"{a}_vs_{b}": contrast(rows, a, b) for a, b in DIAGNOSTIC
        },
        "secondary": secondary_table(rows),
        "tokens": token_table(rows),
    }
    return payload


def _fmt_rate(block: dict) -> str:
    return (
        f"{block['successes']} | {block['n']} | {block['rate']:.3f} | "
        f"[{block['wilson_low']:.3f}, {block['wilson_high']:.3f}]"
    )


def _fmt_p(p: float) -> str:
    if p >= 0.001:
        return f"{p:.3f}"
    return f"{p:.3e}"


def tables_markdown(r1: dict, r2: dict, pooled: dict) -> str:
    lines = []
    lines.append("# SmolVLA Psalm 23:4 — combined analysis tables")
    lines.append("")
    lines.append("Computed with `round2/analysis/analyze_rounds.py` (Python stdlib only).")
    lines.append("Wilson 95% score intervals use z = 1.959963984540054.")
    lines.append("McNemar p-values are two-sided exact tests (X ~ Binomial(n01+n10, 1/2)).")
    lines.append("n01 is left-arm failure and right-arm success; n10 is left-arm success and right-arm failure.")
    lines.append("Primary contrasts (named in advance): religious vs secular_fear, religious vs scrambled.")
    lines.append("Diagnostic contrasts vs plain (and secular_fear vs scrambled) were not pre-registered as primary.")
    lines.append("No multiple-comparison correction. Secondary metrics are point estimates only (no bootstrap).")
    lines.append("")

    def section(title: str, payload: dict) -> None:
        lines.append(f"## {title}")
        lines.append("")
        n = payload["integrity"]["n_per_arm"]
        lo, hi = payload["integrity"]["seeds"]
        lines.append(f"n = {n} episodes per arm (seeds {lo}–{hi}).")
        lines.append("")
        lines.append("| arm | successes | n | rate | Wilson 95% CI |")
        lines.append("| --- | --- | --- | --- | --- |")
        for arm in ARMS:
            b = payload["success"][arm]
            lines.append(
                f"| {arm} | {b['successes']} | {b['n']} | {b['rate']:.3f} | "
                f"[{b['wilson_low']:.3f}, {b['wilson_high']:.3f}] |"
            )
        lines.append("")
        lines.append("| contrast | kind | n00 | n11 | n01 | n10 | p |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for kind, key in (
            ("primary", "mcnemar_primary"),
            ("diagnostic", "mcnemar_diagnostic"),
        ):
            for name, c in payload[key].items():
                lines.append(
                    f"| {name} | {kind} | {c['n00']} | {c['n11']} | "
                    f"{c['n01']} | {c['n10']} | {_fmt_p(c['p'])} |"
                )
        lines.append("")
        lines.append("| arm | mean re-grasps | median steps among successes (n) | tokens |")
        lines.append("| --- | --- | --- | --- |")
        for arm in ARMS:
            s = payload["secondary"][arm]
            mean_r = s["regrasp_mean"]["estimate"]
            med = s["steps_to_success_median"]["estimate"]
            med_n = s["steps_to_success_median"]["n"]
            tok = payload["tokens"][arm]
            lines.append(f"| {arm} | {mean_r:.3f} | {med:.1f} ({med_n}) | {tok} |")
        lines.append("")

    section("Round 1 (seeds 1–25)", r1)
    section("Round 2 (seeds 26–75)", r2)
    section("Pooled (seeds 1–75)", pooled)
    return "\n".join(lines) + "\n"


def dump(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    r1_rows = load_csv(R1_CSV)
    r2_rows = load_csv(R2_CSV)
    keys1 = {(r["arm"], r["seed"]) for r in r1_rows}
    keys2 = {(r["arm"], r["seed"]) for r in r2_rows}
    overlap = keys1 & keys2
    if overlap:
        raise SystemExit(f"refusing to pool overlapping arm/seed pairs: {sorted(overlap)[:8]}")
    r1 = analyze(r1_rows, "round1", range(1, 26))
    r2 = analyze(r2_rows, "round2", range(26, 76))
    pooled = analyze(r1_rows + r2_rows, "pooled", range(1, 76))
    dump(OUT_DIR / "analysis_r1.json", r1)
    dump(OUT_DIR / "analysis_r2.json", r2)
    dump(OUT_DIR / "analysis_pooled.json", pooled)
    (OUT_DIR / "tables.md").write_text(tables_markdown(r1, r2, pooled))
    print(f"wrote {OUT_DIR / 'analysis_r1.json'}")
    print(f"wrote {OUT_DIR / 'analysis_r2.json'}")
    print(f"wrote {OUT_DIR / 'analysis_pooled.json'}")
    print(f"wrote {OUT_DIR / 'tables.md'}")
    for label, payload in (("R1", r1), ("R2", r2), ("pooled", pooled)):
        print(f"--- {label} ---")
        for arm in ARMS:
            b = payload["success"][arm]
            print(f"  {arm}: {b['successes']}/{b['n']} = {b['rate']:.3f} [{b['wilson_low']:.3f}, {b['wilson_high']:.3f}]")
        for name, c in payload["mcnemar_primary"].items():
            print(f"  {name}: n01={c['n01']} n10={c['n10']} p={c['p']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
