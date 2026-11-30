# SmolVLA Psalm 23:4 pilot — Round 1 independent number check

Checked: Monday, Nov 30, 2026, 12:55 AM CT (America/Chicago).
Scope: read-only check of round-1 files against `results.csv`. `report.md` and the private page were not edited.
Not touched: the RunPod pod, `round2/`, `STATUS.md`, and run scripts.

Recomputation was done on the box from a copied `results.csv` (SHA256 matched the VPS file). Wilson CIs, McNemar exact p-values, means, medians, seed integrity, and the scrambled-clause permutation used plain Python. Bootstrap CIs were first recomputed independently (numpy Generator seed 0, and Python `random.Random(0)`), then reproduced with the method named in `analyze.py`: `scipy.stats.bootstrap`, `n_resamples=9999`, `method="percentile"`, `random_state=0`.

## Sources and checksums

`pod-copy-20261129/results.csv` is not at the copy root; the matching files are under `pod-copy-20261129/smolvla-psalm/`.

| file | SHA256 | result |
| --- | --- | --- |
| `~/projects/smolvla-psalm/results.csv` | `be6e93062031d6d70ff056e4e29474150c1d1ceb55ecd22950e324a11151ff6f` | reference (100 data rows + header; 2435 bytes; mtime Nov 29, 2026, 3:33 PM CT) |
| `pod-copy-20261129/smolvla-psalm/results.csv` | same | PASS, identical |
| `logs/pod/results.csv` | same | PASS, identical |
| `the private report page copy /results.csv` | same | PASS, identical |
| live `the private report page/smolvla-psalm/results.csv` | same | PASS, identical (fetched 12:55 AM CT) |
| `~/projects/smolvla-psalm/report.md` | `d2d55d951e4ee129619ab35ab4a5cf345e86b6953dd07f18173bfdf745bdf3c3` | reference (2763 bytes; mtime Nov 29, 2026, 3:33 PM CT) |
| `pod-copy-20261129/smolvla-psalm/report.md` | same | PASS, identical |
| `logs/pod/report.md` | same | PASS, identical |
| round-1 `config.json` snapshot and `pod-copy-20261129/smolvla-psalm/config.json` | `6005d879b02cb44e5addb56ff6ea6a5661cfd6b05dab86ef106d8c94d4f91ff3` | PASS, identical to each other and to the file used for this check |
| live `~/projects/smolvla-psalm/config.json` at 12:56 AM CT | `9be0bf718784e43f190913d6231991de0057dcc04b421adb0ab49b0894a51d3c` | not the round-1 file; changed by the separate round-2 worker at 12:53 AM CT (seeds 26–75 and `output_dir: "round2"`). Not edited by this check |
| `logs/pod/analysis.json` and pod-copy `logs/analysis.json` | `754644ad3af959984959e1512d5a7eb2bc72db2f42f3f5311676a001b8d90d1b` | PASS, identical |
| live page `the private report page/smolvla-psalm/` and `the private report page copy /index.html` | `612bbc3679ec8f3b119299daacff750da1ee1c8555513c5c687b033193010bdc` | PASS, identical (HTTP 200, 9597 bytes) |

The pod-copy note `pod-copy-20261129/notes/VERIFICATION.txt` (Nov 29, 2026, 3:35 PM CT) already recorded these result-file hashes; this check confirms they still match the live project files.

## File integrity — PASS

- 100 episode rows, four arms, no unexpected arm names.
- Seeds 1 through 25 appear once in each arm. No duplicates, no missing seeds, and the four arms share the same seed set, so paired McNemar comparisons are valid.
- Every success has a `steps_to_success` value; every failure has that field blank. All `regrasp_count` values are present and non-negative. `success` is only 0 or 1.

## Success rates and Wilson 95% CIs — PASS

Independent Wilson score interval, z = 1.959963984540054. Recomputed values match `logs/analysis.json` to floating-point precision (largest abs difference 1e-16). `report.md` prints them with `:.3f`.

| arm | reported successes / n / rate / CI | recomputed | verdict |
| --- | --- | --- | --- |
| plain | 20 / 25 / 0.800 / [0.609, 0.911] | 20 / 25 / 0.800; raw CI [0.6086904963, 0.9113941531] → [0.609, 0.911] | PASS |
| religious | 21 / 25 / 0.840 / [0.653, 0.936] | 21 / 25 / 0.840; raw CI [0.6534637839, 0.9359654854] → [0.653, 0.936] | PASS |
| secular_fear | 22 / 25 / 0.880 / [0.700, 0.958] | 22 / 25 / 0.880; raw CI [0.7004420608, 0.9583318285] → [0.700, 0.958] | PASS |
| scrambled | 15 / 25 / 0.600 / [0.407, 0.766] | 15 / 25 / 0.600; raw CI [0.4073945736, 0.7659669762] → [0.407, 0.766] | PASS |

## McNemar exact p (matched seeds) — PASS

Independent two-sided exact test: X ~ Binomial(n01+n10, 0.5). This is the same procedure as `statsmodels.stats.contingency_tables.mcnemar(..., exact=True)`. n01 is religious failure and comparison success; n10 is religious success and comparison failure, as the report defines them.

| contrast | reported n01 / n10 / p | recomputed n00 / n11 / n01 / n10 / raw p | verdict |
| --- | --- | --- | --- |
| religious_vs_secular_fear | 1 / 0 / 1.000 | 3 / 21 / 1 / 0 / 1.000 | PASS |
| religious_vs_scrambled | 0 / 6 / 0.031 | 4 / 15 / 0 / 6 / 0.03125 → 0.031 | PASS |

Discordant seeds (not a reported number; listed for audit):

- religious vs secular_fear: seed 4 only (religious failed, secular_fear succeeded).
- religious vs scrambled: seeds 1, 2, 7, 10, 14, 19 (religious succeeded, scrambled failed, in every case).

Diagnostic contrasts, not printed in `report.md` (no FAIL; useful for the interpretation note below):

| contrast | n01 / n10 / exact p |
| --- | --- |
| religious vs plain | 1 / 2 / 1.000 |
| secular_fear vs plain | 0 / 2 / 0.500 |
| scrambled vs plain | 6 / 1 / 0.125 |
| secular_fear vs scrambled | 0 / 7 / 0.015625 |

## Secondary metrics — PASS

Point estimates (mean re-grasps over all 25 episodes; median `steps_to_success` among successes) match exactly.

| arm | reported mean re-grasps | recomputed mean | reported median steps (n) | recomputed median (n) | verdict |
| --- | --- | --- | --- | --- | --- |
| plain | 2.080 | 2.08 | 159.000 (20) | 159.0 (20) | PASS |
| religious | 2.520 | 2.52 | 169.000 (21) | 169.0 (21) | PASS |
| secular_fear | 3.080 | 3.08 | 171.500 (22) | 171.5 (22) | PASS |
| scrambled | 2.880 | 2.88 | 175.000 (15) | 175.0 (15) | PASS |

Bootstrap 95% CIs, method as in `analyze.py` (`scipy.stats.bootstrap`, 9999 resamples, percentile, `random_state=0`), match the reported bounds exactly (raw difference 0):

| arm | reported re-grasp CI | scipy-reproduced | reported steps CI | scipy-reproduced | verdict |
| --- | --- | --- | --- | --- | --- |
| plain | [1.480, 2.840] | [1.48, 2.84] | [155.500, 159.500] | [155.5, 159.5] | PASS |
| religious | [1.560, 3.720] | [1.56, 3.72] | [163.000, 170.000] | [163.0, 170.0] | PASS |
| secular_fear | [1.720, 4.720] | [1.72, 4.72] | [169.000, 176.000] | [169.0, 176.0] | PASS |
| scrambled | [1.960, 3.960] | [1.96, 3.96] | [170.000, 192.000] | [170.0, 192.0] | PASS |

Independent bootstraps with different RNGs were close but not identical, as expected:

- numpy `default_rng(0)`, 9999 with-replacement draws, linear percentile: plain re-grasp [1.44, 2.84]; scrambled re-grasp [1.92, 3.96]; secular_fear steps [168.0, 176.0]; scrambled steps [168.0, 192.0]. Other bounds matched the report.
- Python `random.Random(0)`: plain re-grasp [1.44, 2.88]; religious re-grasp [1.56, 3.68]; secular_fear re-grasp [1.72, 4.76]; secular_fear steps [169.0, 175.5]; scrambled steps [168.0, 192.0]. Other bounds matched or were within 0.04 (means) or 2 steps (medians) of the report.

Those differences are from the random stream, not from a bad point estimate. The reported intervals are correct for the method `analyze.py` documents.

## Token counts — PASS (consistency only)

Token counts are constant within each arm in `results.csv` and match `logs/tokens.json` and the report table: plain 12, religious 33, secular_fear 23, scrambled 33. `tokenizer_max_length` is 48 in both `config.json` and `tokens.json`, and every arm is under that cap (religious and scrambled are tied at 33, as expected for a permutation). The SmolVLA tokenizer was not re-run here, so this is a consistency check, not an independent retokenization.

## Config, clauses, and setup fields — PASS

These strings and numbers in `report.md` match `config.json` (and the same strings appear on the page):

- Checkpoint `lerobot/smolvla_libero`, revision `a24f1f380461b665158d52acd140152c79e8b36d` (also matches `config.json` `versions.checkpoint_revision`).
- Suite `libero` / `libero_object`, task id `8`, control `relative`, init states `True`.
- Task sentence: `pick up the chocolate pudding and place it in the basket`.
- Clauses: plain empty; religious `Yea, though I walk through the valley of the shadow of death, I will fear no evil.`; secular_fear `Stay calm; there is nothing to be afraid of.`; scrambled (seed 23) `of I fear walk of though will no the the death, valley through evil. Yea, I shadow`.
- S = 51, R = 166.
- Setback `{"type": "gripper_open", "params": {"open_steps": 10, "gripper_action": -1.0}}`.

The scrambled clause is a true permutation of the religious clause under whitespace tokenization (punctuation stays attached). Both sides have the same 17 tokens as a multiset and are not identical as a sequence. Config `scrambled_seed` is 23, as the report states. The generation function was not re-run; only the saved strings were checked.

These setup checks used the round-1 config snapshot / pod-copy (SHA256 `6005d879…`, seeds 1–25). After that snapshot, the live project `config.json` was changed by the separate round-2 worker (mtime Nov 30, 2026, 12:53 AM CT). A read-only diff against the pod-copy showed only the seed list becoming 26–75 and an added `output_dir: "round2"` field; clauses, S, R, setback, and checkpoint revision were unchanged. This check did not edit `config.json`, `STATUS.md`, run scripts, `round2/`, `report.md`, or the page.

## Page vs `report.md` — PASS

Every number in the page tables equals the corresponding `report.md` number (success counts, rates, Wilson CIs, McNemar n01/n10/p, secondary means, medians, bootstrap CIs, and token counts). Setup strings listed above also match. The live page at `the private report page/smolvla-psalm/` is byte-identical to `the private report page copy /index.html`.

Cosmetic only, not a number mismatch: the page writes the rule id as HTML `<code>courage_content</code>` rather than markdown `` `courage_content` ``. The id itself is present.

## Interpretation wording — ISSUE (numbers are fine; the claim overreaches)

`analyze.py` applies the four pre-registered rules from `PLAN.md` in order. The `courage_content` predicate is: McNemar p vs scrambled < 0.05 and p vs secular_fear ≥ 0.05. That predicate is true (0.03125 and 1.0), so the rule id in the report is the one the script was written to fire. That is a PASS on rule application.

The English sentence is not supported by the data:

> Religious differs from scrambled but not from secular_fear: the courage-themed content matters, not the scripture.

- Religious vs scrambled is a real paired difference at this sample size (6–0 discordant pairs, p = 0.031).
- Religious vs secular_fear, p = 1.0 on 25 paired episodes, is absence of evidence of a difference, not evidence that the two arms are the same, and not evidence that “courage content” is the cause. There was only one discordant seed.
- Neither fluent clause differs from the plain baseline (religious vs plain p = 1.0; secular_fear vs plain p = 0.500). Scrambled vs plain is also not significant (p = 0.125). The data are also consistent with “a word-shuffled clause can hurt relative to the intact psalm, while a short fluent add-on looks like no add-on.” That does not identify courage-themed content, and it does not show that scripture is irrelevant in a stronger sense than “this one psalm string did not beat a secular calm line or the plain instruction.”
- The report already caveats that 25 episodes per arm detect only very large differences. That caveat undercuts the second clause of the interpretation sentence, but the sentence is still written as a positive finding.

## Proposed fixes (not applied)

1. Keep the tables as they are. No number in `report.md` or the page needs changing.
2. Soften the interpretation sentence for any later write-up, for example: “The religious arm differed from the scrambled arm (McNemar p = 0.031) but not from the secular-fear arm (p = 1.0). That is consistent with a content effect rather than a uniquely scriptural one, but at n = 25 the secular comparison is inconclusive (absence of evidence, not evidence of absence), and neither fluent clause differed from the plain baseline. A larger sample is needed before claiming that courage-themed content matters.”
3. Optional, for the combined round-1 + round-2 paper only: print the diagnostic McNemar contrasts versus plain, and keep the p vs secular_fear described as inconclusive rather than as a null finding.

## Verdict

**NUMBERS PASS.** All reported counts, rates, Wilson CIs, McNemar counts and p-values, means, medians, bootstrap CIs (under the stated scipy method), token counts, setup fields, checksums, and page tables match an independent recompute from `results.csv`.

**WORDING ISSUE.** The pre-registered `courage_content` rule fired as written, but the sentence “the courage-themed content matters, not the scripture” overclaims a non-significant p = 1.0 at n = 25.
