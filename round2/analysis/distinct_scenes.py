#!/usr/bin/env python3
"""Sensitivity analysis on the 50 distinct starting scenes (seeds 1-50), plus scene-repeat outcome agreement.
Standard library only. Run from anywhere; paths are relative to the repository root."""
import csv, json
from math import comb, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = {}
for f in ("results.csv", "round2/results.csv"):
    for r in csv.DictReader(open(ROOT / f)):
        R[(r["arm"], int(r["seed"]))] = int(r["success"])
ARMS = ["plain", "religious", "secular_fear", "scrambled"]
CONTRASTS = [("religious", "secular_fear", "primary"), ("religious", "scrambled", "primary"),
             ("religious", "plain", "diagnostic"), ("secular_fear", "plain", "diagnostic"),
             ("scrambled", "plain", "diagnostic"), ("secular_fear", "scrambled", "diagnostic")]
Z = 1.959963984540054

def wilson(k, n):
    p = k / n
    c = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    h = Z * sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return round(c - h, 3), round(c + h, 3)

def mcnemar(a, b, seeds):
    n00 = sum(R[(a, s)] == 0 and R[(b, s)] == 0 for s in seeds)
    n11 = sum(R[(a, s)] == 1 and R[(b, s)] == 1 for s in seeds)
    n01 = sum(R[(a, s)] == 0 and R[(b, s)] == 1 for s in seeds)
    n10 = sum(R[(a, s)] == 1 and R[(b, s)] == 0 for s in seeds)
    m = n01 + n10
    p = min(1.0, 2 * sum(comb(m, i) for i in range(min(n01, n10) + 1)) / 2 ** m) if m else 1.0
    return dict(left=a, right=b, n00=n00, n11=n11, n01=n01, n10=n10, p=p)

seeds = range(1, 51)
out = {
    "seeds": "1-50 (one episode per distinct starting scene)",
    "arms": {a: dict(successes=sum(R[(a, s)] for s in seeds), n=50, wilson95=wilson(sum(R[(a, s)] for s in seeds), 50)) for a in ARMS},
    "contrasts": [dict(mcnemar(a, b, seeds), kind=k) for a, b, k in CONTRASTS],
    "repeat_agreement_s_vs_s_plus_50": {a: sum(R[(a, s)] == R[(a, s + 50)] for s in range(1, 26)) for a in ARMS},
}
print(json.dumps(out, indent=2))
(Path(__file__).parent / "distinct_scenes.json").write_text(json.dumps(out, indent=2) + "\n")
