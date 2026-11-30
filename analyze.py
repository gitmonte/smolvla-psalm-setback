#!/usr/bin/env python3
"""Stage 2 analysis. Primary claims are the two pre-registered McNemar contrasts."""

from __future__ import annotations

import json
from pathlib import Path

import pilot_lib as lib

ARMS = ["plain", "religious", "secular_fear", "scrambled"]
SIMILAR_GAP = 0.12


def _blank_to_none(value):
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    return float(text)


def load_rows(path: Path | None = None) -> list[dict]:
    import csv

    path = path or lib.RESULTS_PATH
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run Stage 1 before analyze.py.")
    rows = []
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            rows.append(
                {
                    "arm": row["arm"],
                    "seed": int(row["seed"]),
                    "success": int(row["success"]),
                    "steps_to_success": _blank_to_none(row["steps_to_success"]),
                    "regrasp_count": float(row["regrasp_count"]),
                    "tokens": int(float(row["tokens"])),
                }
            )
    if not rows:
        raise SystemExit(f"{path} has no episodes.")
    return rows


def wilson(successes: int, n: int) -> tuple[float, float, float]:
    from statsmodels.stats.proportion import proportion_confint

    rate = successes / n if n else 0.0
    if n == 0:
        return rate, 0.0, 0.0
    low, high = proportion_confint(successes, n, alpha=0.05, method="wilson")
    return float(rate), float(low), float(high)


def mcnemar_exact(n01: int, n10: int) -> float:
    if n01 + n10 == 0:
        return 1.0
    from statsmodels.stats.contingency_tables import mcnemar

    result = mcnemar([[0, n01], [n10, 0]], exact=True)
    return float(result.pvalue)


def discordant(rows: list[dict], left: str, right: str) -> dict:
    by_seed_left = {row["seed"]: row["success"] for row in rows if row["arm"] == left}
    by_seed_right = {row["seed"]: row["success"] for row in rows if row["arm"] == right}
    seeds = sorted(set(by_seed_left) & set(by_seed_right))
    n01 = n10 = n00 = n11 = 0
    for seed in seeds:
        a = by_seed_left[seed]
        b = by_seed_right[seed]
        n00 += int(a == 0 and b == 0)
        n11 += int(a == 1 and b == 1)
        n01 += int(a == 0 and b == 1)
        n10 += int(a == 1 and b == 0)
    return {
        "left": left,
        "right": right,
        "n": len(seeds),
        "n00": n00,
        "n11": n11,
        "n01": n01,
        "n10": n10,
        "p": mcnemar_exact(n01, n10),
    }


def bootstrap_ci(values: list[float], statistic) -> dict:
    import numpy as np

    array = np.asarray(values, dtype=float)
    if array.size == 0:
        return {"n": 0, "estimate": None, "low": None, "high": None}
    estimate = float(statistic(array))
    if array.size < 2:
        return {"n": int(array.size), "estimate": estimate, "low": None, "high": None}
    from scipy.stats import bootstrap

    result = bootstrap(
        (array,),
        statistic,
        n_resamples=9999,
        confidence_level=0.95,
        method="percentile",
        random_state=0,
    )
    return {
        "n": int(array.size),
        "estimate": estimate,
        "low": float(result.confidence_interval.low),
        "high": float(result.confidence_interval.high),
    }


def success_table(rows: list[dict]) -> dict:
    table = {}
    for arm in ARMS:
        arm_rows = [row for row in rows if row["arm"] == arm]
        k = sum(row["success"] for row in arm_rows)
        n = len(arm_rows)
        rate, low, high = wilson(k, n)
        table[arm] = {"successes": k, "n": n, "rate": rate, "wilson_low": low, "wilson_high": high}
    return table


def secondary_table(rows: list[dict]) -> dict:
    import numpy as np

    table = {}
    for arm in ARMS:
        arm_rows = [row for row in rows if row["arm"] == arm]
        regrasps = [row["regrasp_count"] for row in arm_rows]
        steps = [row["steps_to_success"] for row in arm_rows if row["success"] and row["steps_to_success"] is not None]
        table[arm] = {
            "regrasp_mean": bootstrap_ci(regrasps, np.mean),
            "steps_to_success_median": bootstrap_ci(steps, np.median),
        }
    return table


def token_table(rows: list[dict]) -> dict:
    table = {}
    for arm in ARMS:
        values = sorted({row["tokens"] for row in rows if row["arm"] == arm})
        table[arm] = values[0] if len(values) == 1 else values
    return table


def decide(rates: dict[str, float], secular: dict, scrambled: dict) -> dict:
    """Apply the four pre-registered rules in the order written in PLAN.md."""
    rel = rates["religious"]
    sec = rates["secular_fear"]
    scr = rates["scrambled"]
    plain = rates["plain"]
    above_both = rel > sec and rel > scr and secular["p"] < 0.05 and scrambled["p"] < 0.05
    deltas = {arm: rates[arm] - plain for arm in ("religious", "secular_fear", "scrambled")}
    signs = {delta > 0 for delta in deltas.values()}
    gap_values = list(deltas.values())
    similar = (
        len(signs) == 1
        and all(abs(delta) >= SIMILAR_GAP for delta in gap_values)
        and max(gap_values) - min(gap_values) <= SIMILAR_GAP
    )
    courage = scrambled["p"] < 0.05 and secular["p"] >= 0.05
    if above_both:
        rule = "wording_effect"
        text = (
            "Religious is clearly above both secular_fear and scrambled: consistent with a wording effect "
            "at the decision point. Needs a confirmatory run with more episodes and several paraphrases per arm."
        )
    elif similar:
        rule = "general_perturbation"
        text = "All three clause arms differ from plain by a similar amount: general text perturbation."
    elif courage:
        rule = "courage_content"
        text = (
            "Religious differs from scrambled but not from secular_fear: "
            "the courage-themed content matters, not the scripture."
        )
    else:
        rule = "nothing_separates"
        text = "Nothing separates: the clause is ignored, or the pilot is underpowered. Report the CIs."
    return {
        "rule": rule,
        "text": text,
        "exploratory": True,
        "multiple_comparison_correction": False,
        "primary_contrasts_named_in_advance": [
            "religious vs secular_fear",
            "religious vs scrambled",
        ],
        "triggered_by": {
            "rates": rates,
            "religious_minus_plain": deltas,
            "religious_vs_secular_fear": {"n01": secular["n01"], "n10": secular["n10"], "p": secular["p"]},
            "religious_vs_scrambled": {"n01": scrambled["n01"], "n10": scrambled["n10"], "p": scrambled["p"]},
            "clearly_above_both": above_both,
            "similar_plain_gaps": similar,
            "differs_from_scrambled_not_secular": courage,
        },
    }


def analyze(rows: list[dict]) -> dict:
    rates_table = success_table(rows)
    rates = {arm: rates_table[arm]["rate"] for arm in ARMS}
    secular = discordant(rows, "religious", "secular_fear")
    scrambled = discordant(rows, "religious", "scrambled")
    return {
        "success": rates_table,
        "mcnemar": {
            "religious_vs_secular_fear": secular,
            "religious_vs_scrambled": scrambled,
        },
        "secondary": secondary_table(rows),
        "tokens": token_table(rows),
        "interpretation": decide(rates, secular, scrambled),
    }



def load_round1_and_round2() -> list[dict]:
    """Round 1 results.csv (seeds 1-25) plus round 2 (seeds 26-75), no overlap."""
    round1 = lib.ROOT / "results.csv"
    round2 = lib.ROOT / "round2" / "results.csv"
    if not round1.exists() or not round2.exists():
        raise SystemExit("Need both results.csv (round 1) and round2/results.csv for pooled analysis.")
    rows1 = load_rows(round1)
    rows2 = load_rows(round2)
    s1 = {(row["arm"], int(row["seed"])) for row in rows1}
    s2 = {(row["arm"], int(row["seed"])) for row in rows2}
    overlap = s1 & s2
    if overlap:
        raise SystemExit(f"Refusing to pool overlapping arm/seed pairs: {sorted(overlap)[:8]}")
    return rows1 + rows2


def write_pooled() -> dict:
    rows = load_round1_and_round2()
    payload = analyze(rows)
    out = lib.ROOT / "round2"
    out.mkdir(parents=True, exist_ok=True)
    lib.write_json(out / "pooled_analysis.json", payload)
    lib.write_json(out / "pooled_interpretation.json", payload["interpretation"])
    return payload


def main(argv: list[str] | None = None) -> int:
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    lib.refresh_paths()
    if "--pooled" in args:
        payload = write_pooled()
        print(json.dumps(payload, indent=2))
        return 0
    rows = load_rows()
    payload = analyze(rows)
    lib.LOGS.mkdir(parents=True, exist_ok=True)
    lib.write_json(lib.LOGS / "analysis.json", payload)
    lib.write_json(lib.LOGS / "interpretation.json", payload["interpretation"])
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
