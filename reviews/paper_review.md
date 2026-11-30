# Paper review: combined SmolVLA Psalm 23:4 report

VERDICT: FAIL

## Summary

`round2/paper.md` and `round2/paper.html` are the same report. The interpretation stays inside the round-1 wording: religious and secular courage prompts were indistinguishable at this sample size, and both beat the scrambled control. Primary contrasts are religious versus secular_fear and religious versus scrambled. Contrasts versus plain, including pooled religious versus plain \(p = 0.049\), are labeled diagnostic and are not treated as confirmatory. The paper does not claim that scripture does not matter, does not treat a non-significant McNemar test as proof the arms are the same, and does not treat the ICMI language-model result as the same system.

Methods, Stage 0, the clause strings, and the Hwang (2026) credit check out. The HTML and Markdown agree with each other, including on the one bad digit below. No project-owner name, private IP, VPS host, or `/home` path appears.

One McNemar p-value is rounded the wrong way. That is the only number that does not match the analysis files. The paper was not edited.

## Must-fix

1. Round 2, secular_fear versus scrambled, is printed as \(4.00 \times 10^{-5}\) in both `round2/paper.md` (results table in §3.2) and `round2/paper.html`. The raw two-sided exact p-value in `analysis_r2.json` is \(4.00543212890625 \times 10^{-5}\). `round2/analysis/tables.md` prints `4.005e-05`. Three-significant-figure rounding, which is what the paper uses for the other small p-values (`1.45 × 10^{-4}`, `2.98 × 10^{-6}`, `4.17 × 10^{-7}`), is \(4.01 \times 10^{-5}\). Python `format(p, ".2e")` also returns `4.01e-05`. Replace `4.00` with `4.01` in both files. The discordant counts for that row (n00=7, n11=23, n01=1, n10=19) are already correct. This is a diagnostic contrast. The significance call does not change.

## Nits

1. The abstract’s “5 vs 2 discordant pairs” for pooled religious versus secular_fear is n01=5, n10=2: secular_fear succeeded and religious failed on 5 seeds, and the reverse happened on 2. The nearby “23 vs 1”, the round-1 “6–0”, and the round-2 “17 vs 1” put the religious-side discordant wins first (n10 vs n01). The counts are right. The order is easy to read backwards. Name the direction, or use the same n01 / n10 order as the table.

2. The introduction quotes “Yea, though I walk through the valley of the shadow of death, I will fear no evil.” as the text Hwang tested. Hwang (2026) prepended the full KJV verse, which continues “for thou art with me; thy rod and thy staff they comfort me.” This experiment appended only the shorter string, and Methods quotes that string exactly. “The shared test text is Psalm 23:4” is accurate as a verse label and loose as a string match. An ellipsis, or one clause saying the robot prompt stops after “evil,” would close the gap.

3. “the same tokenizer length (33 tokens), as the psalm clause” attaches 33 to the clause. Token counts in `tokens.json` and both gate logs are full prompts: plain 12, religious 33, secular_fear 23, scrambled 33, under `tokenizer_max_length` 48. Religious and scrambled match. The clause alone is not 33 tokens.

4. Discussion calls the secular arm “one secular paraphrase.” The frozen clause is “Stay calm; there is nothing to be afraid of.” Methods correctly calls it a secular courage line. It is not a paraphrase of the verse.

5. “The religious arm was not worse than the secular arm, and it was not better” is a step stronger than the sentence beside it, which correctly says a non-significant McNemar test is absence of evidence. The limitations already say this is not an equivalence test. The shorter “was not worse / was not better” line can go.

6. “A pre-registered pilot with two sequential rounds” is a little broad. `PLAN.md` named the two primary contrasts and a 25-seed pilot in advance. Round 2 (seeds 26–75) and the pool are a later extension on the frozen configuration. The paper already says the analysis is exploratory and that round 2 was added. Softening “pre-registered” so it covers the contrasts and the frozen setup, and not the pooled sample size, would match the plan.

## Numbers

Confirmed, with one exception. Every success count, n, rate, and Wilson 95% CI printed to three decimals matches `tables.md` and the raw bounds in `analysis_r1.json`, `analysis_r2.json`, and `analysis_pooled.json` (half-up rounding). Every McNemar n00, n11, n01, and n10 matches. Every p-value matches except the round-2 secular_fear-versus-scrambled value in the must-fix item. Secondary means and medians match, including pooled re-grasp means 3.507, 2.427, 2.667, and 3.080 from the repeating raw values 3.5066…, 2.4266…, 2.6666…, and 3.08.

Checked rows:

| set | successes (plain, religious, secular_fear, scrambled) | primary p (secular_fear, scrambled) |
| --- | --- | --- |
| Round 1, n=25 | 20, 21, 22, 15 | 1.000, 0.031 |
| Round 2, n=50 | 32, 40, 42, 24 | 0.688, \(1.45 \times 10^{-4}\) |
| Pooled, n=75 | 52, 61, 64, 39 | 0.453, \(2.98 \times 10^{-6}\) |

Wilson intervals in the paper match the three-decimal rounding of the JSON bounds, including the near-ties 0.669628… → 0.670, 0.887562… → 0.888, 0.714857… → 0.715, 0.347971… → 0.348, 0.581695… → 0.582, and 0.710714… → 0.711. Diagnostic p-values 0.016 (raw 0.015625), 0.688 (raw 0.6875), 0.057, 0.013, 0.077, 0.049 (raw 0.04904), 0.004, 0.011, and \(4.17 \times 10^{-7}\) (raw 4.172e-07) match.

`paper.md` and `paper.html` carry the same counts, rates, intervals, p-values, and interpretation. They also share the `4.00 × 10^{-5}` typo.

## Other checks

Primary versus diagnostic labels are correct in all three McNemar tables. The prose keeps versus-plain results, including \(p = 0.049\), in the diagnostic class and says that result is not confirmatory.

Overclaim check passed. The report says a non-significant test is absence of evidence, says it does not claim that scripture does not matter, and says it does not isolate “courage-themed content” as the cause. It says a direct numerical comparison with Hwang (2026) would be a mistake because a fine-tuned VLA is a different system. Limitations include a single task, simulation only, exploratory analysis, and no multiple-comparison correction.

Methods match `config.json`, the round-1 and round-2 `gate_env.json` files, `logs/pod/stage0_report.md`, `language_check.json`, `calibration.json`, and `round2/logs/stage0_status.json`:

- Checkpoint `lerobot/smolvla_libero`, revision `a24f1f380461b665158d52acd140152c79e8b36d`.
- LIBERO `libero_object` task 8, task sentence “pick up the chocolate pudding and place it in the basket”.
- Clauses match, including the secular line and the scrambled string. Regenerating `random.Random(23).shuffle` on the religious whitespace tokens reproduces that scrambled string. The two clauses are the same 17-token multiset.
- Gripper-open setback, 10 steps at `gripper_action = -1.0`, \(S = 51\), \(R = 166\). Calibration plain recovery was 0.8, inside the 15–85% band. The paper states the band, not the 0.8 figure.
- Seeds 1–25 (100 episodes) then 26–75 (200 episodes); pooled 75 unique seeds and 300 episodes. Analysis integrity flags are ok. `recheck.md` reports no overlapping arm/seed pairs.
- Round 1 baseline 6/10 and language swap 0.60 to 0.00 (gap 0.60, rule floor 0.20). Smoke episodes succeeded in both rounds.
- Round 2 status text is “gates 1-2 only; frozen S, R, and setback were not changed.” Gate 1 is environment and checkpoint load. Gate 2 is the smoke episode. LeRobot 0.7.0, PyTorch 2.8.0+cu129, CUDA 12.9, MuJoCo 3.8.1, hf-libero 0.1.5, NVIDIA L4 on both pods. `n_action_steps = 1`, `chunk_size = 50`, `tokenizer_max_length = 48`.

ICMI credit is correct and the URLs were live on this check (30 November 2026):

- Hwang, Tim. “As I Walk Through the Valley: Emotion as a Psalm Effect Driver.” ICMI Working Paper No. 22. Institute for a Christian Machine Intelligence. May 11, 2026.
- HTML `https://icmi-proceedings.com/ICMI-022-through-the-valley.html` returned HTTP 200.
- PDF `https://icmi-proceedings.com/ICMI-022-through-the-valley.pdf` returned HTTP 200 (application/pdf, 1152065 bytes).
- The cited courage rates, 55.9% vanilla, 76.4% psalm, and 55.8% length-matched Wikipedia, match the ICMI abstract and Table 3. The paper is right that Hwang prepended the verse.

Privacy check passed on both paper files. Cited names are Hwang, the SmolVLA and LIBERO authors, McNemar, and Wilson. The public snapshot `this repository` also returned HTTP 200. That URL is a GitHub handle, not a personal name, a private IP, a VPS host, or a `/home` path.

## Edits

None. The paper files were not changed.
