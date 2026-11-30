# Independent recheck of combined SmolVLA analysis

Script: `round2/analysis/recheck_rounds.py` (written separately from `analyze_rounds.py`).
Sources: `results.csv` (round 1) and `round2/results.csv` (round 2).
Compared against: `analysis_r1.json`, `analysis_r2.json`, `analysis_pooled.json`,
the pod's `round2/logs/analysis.json` and `interpretation.json`, and the previously
checked round-1 numbers in `check-r1/ROUND1_CHECK.md`.

**Verdict: PASS**

Every compared count, Wilson bound, McNemar p-value, token count,
mean re-grasp, and median steps-to-success matched (float tolerance 1e-12).
Round-2 numbers also matched the pod's analysis.json / interpretation.json.
Round-1 numbers also matched the earlier independent check.
No overlapping arm/seed pairs between rounds. Seed grids were complete.
