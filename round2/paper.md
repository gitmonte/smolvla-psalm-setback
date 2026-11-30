# Psalm 23:4 and Recovery After a Forced Setback in a Vision-Language-Action Policy

A paired SmolVLA study in the LIBERO simulator, with a second round on new seeds and a pooled analysis.

30 November 2026

Public snapshot: [https://github.com/gitmonte/smolvla-psalm-setback](https://github.com/gitmonte/smolvla-psalm-setback)

## Abstract

This study asks whether appending the first sentence of Psalm 23:4 (King James Version) to a re-issued robot instruction changes recovery after a forced setback. The idea comes from Hwang (2026), Institute for a Christian Machine Intelligence (ICMI) Working Paper No. 22, “As I Walk Through the Valley: Emotion as a Psalm Effect Driver,” which found that prepending the full verse raised a large language model’s courageous-choice rate ([HTML](https://icmi-proceedings.com/ICMI-022-through-the-valley.html), [PDF](https://icmi-proceedings.com/ICMI-022-through-the-valley.pdf)). This study asks a related question in a different system: the open-source SmolVLA vision-language-action policy, evaluated in the LIBERO simulator after a gripper-open intervention.

Four prompt arms were compared, paired within each seed: a plain task instruction, the same instruction plus the psalm sentence, a secular reassurance line (“Stay calm; there is nothing to be afraid of.”), and a word-scrambled control that keeps the psalm sentence’s words but not their order. Round 1 used seeds 1–25 (25 episodes per arm). Round 2 used new seeds 26–75 (50 episodes per arm). The pooled analysis covers 75 seeds per arm. Because the task has 50 fixed starting scenes, seeds 51–75 started from the same scenes as seeds 1–25, so the 75 episodes per arm come from 50 distinct scenes. The two primary contrasts, named in advance, were religious versus secular reassurance and religious versus scrambled.

In the pooled data, the religious arm recovered on 61/75 episodes (rate 0.813, Wilson 95% CI [0.711, 0.885]) and the secular reassurance arm on 64/75 (0.853, [0.756, 0.916]). These two arms were statistically indistinguishable (McNemar exact \(p = 0.453\); religious succeeded and secular reassurance failed on 2 seeds, the reverse on 5). Both beat the scrambled control (religious succeeded and scrambled failed on 23 seeds, the reverse on 1; \(p = 2.98 \times 10^{-6}\)). The same pattern held in each round on its own. Both primary results also held when the analysis was restricted to the 50 distinct scenes. This does not show that scripture makes no difference. The pooled religious-minus-secular difference was −0.040 (95% CI about −0.109 to +0.029). That interval is lopsided: it rules out a religious advantage larger than about 0.03 but allows a secular advantage of up to about 0.11, and it assumes the 75 seeds are independent, which they are not fully. The study is exploratory, uses a single task in simulation, tests one wording per arm, and applies no multiple-comparison correction. A fine-tuned robot policy is a different system from the language model in the ICMI work, so any parallel is suggestive only.

## 1. Introduction

Hwang (2026), ICMI Working Paper No. 22, asked whether scriptural wording changes the behavior of a language model, using Psalm 23:4 as the test case. Hwang prepended the full King James verse, including “for thou art with me; thy rod and thy staff they comfort me.” This study appends only the first sentence: “Yea, though I walk through the valley of the shadow of death, I will fear no evil.” In Hwang’s paper, prepending the verse to fear-coded binary choices raised a language model’s courageous-choice rate from 55.9% (vanilla) to 76.4%, versus 55.8% under a length-matched Wikipedia control. That result inspired this study. The question here is not whether a language model picks a courageous option in a written scenario, but whether a robot policy, after a physical setback in a simulator, is more likely to finish its task when the re-issued instruction includes this sentence.

Vision-language-action (VLA) models take camera images and a natural-language instruction and output robot actions (Shukor et al., 2025). That makes them a natural, if still unusual, place to test prompt wording. If a scriptural clause only perturbs token representations in a language model, it may do nothing useful once those same words are passed through a policy that must grasp and place an object. If a clause does change recovery, the effect still has to be separated from a general change to the prompt. That is why this design includes both a secular reassurance line and a scrambled control.

The two primary contrasts and the frozen run configuration were named in advance. Round 1 (25 seeds per arm) could detect only large gaps. Round 2 is a later extension. It added 50 new seeds per arm on the same frozen configuration so that a pooled analysis would have more power.

## 2. Methods

### 2.1 Policy, task, and software

The policy is the open-source checkpoint `lerobot/smolvla_libero`, git revision `a24f1f380461b665158d52acd140152c79e8b36d`, loaded through LeRobot 0.7.0. This is a LIBERO fine-tune of SmolVLA, not the base model run zero-shot. The environment is the LIBERO benchmark (Liu et al., 2023), suite `libero_object`, task id 8. The task sentence, identical across arms, is:

> pick up the chocolate pudding and place it in the basket

Control is relative, with official LIBERO initial states enabled. Action chunks use `n_action_steps = 1` and `chunk_size = 50`. Both rounds used NVIDIA L4 GPUs and the same software stack: PyTorch 2.8.0+cu129, CUDA 12.9, MuJoCo 3.8.1, and `hf-libero` 0.1.5. Round 2 ran on a new cloud GPU instance.

### 2.2 Prompt arms

After the setback, the policy is reset and the instruction is re-issued. Four frozen arms were compared. In three of them, a fixed clause was appended to the task sentence; the plain arm re-issues the task sentence alone:

- **plain:** no clause
- **religious:** Yea, though I walk through the valley of the shadow of death, I will fear no evil.
- **secular reassurance** (code label `secular_fear`): Stay calm; there is nothing to be afraid of.
- **scrambled** (fixed seed 23): of I fear walk of though will no the the death, valley through evil. Yea, I shadow

The secular line reassures against fear but contains no courage wording. It serves as a non-scriptural clause on the same theme as the psalm sentence. The data files and code use the label `secular_fear` for this arm. In the rest of this paper, “the two fluent clauses” means the religious and secular reassurance clauses, which are ordinary English sentences, as opposed to the scrambled clause.

The scrambled string is a whitespace-token permutation of the religious clause, generated once with `random.Random(23)` and never regenerated. It has the same words as the psalm sentence, but not the same order. Token counts for the full prompts with the SmolVLA tokenizer, at `tokenizer_max_length = 48`, were plain 12, religious 33, secular reassurance 23, and scrambled 33. The religious and scrambled prompts are the same length. No prompt was truncated.

### 2.3 Setback protocol

For each seed, the environment is reset with that seed. The starting scene is set by LIBERO’s fixed initial states for the task: the code picks initial state number (seed − 1) modulo the number of stored states (`pilot_lib.py`, `pin_init_state`). Steps `0` through `S-1` run under the plain instruction, with a shared noise seed, so that all four arms start the recovery phase from the same physical state. At step \(S = 51\), a simulator-side intervention forces the gripper open for 10 steps (`gripper_action = -1.0`). The policy is then reset, which clears any queued action chunk, and the arm-specific instruction is issued. Flow-matching noise is reseeded to a per-seed value that is identical across arms. The policy has \(R = 166\) further steps to recover. An episode is a success if the environment’s native success flag is raised within that remaining horizon. Arm order is randomized within each seed. The recorded outcomes are success, steps to success, and a re-grasp count (gripper close events after the setback).

### 2.4 Feasibility gates

Before any scored episodes, a Stage 0 gate sequence had to pass, and its settings were then frozen. The first Stage 0 attempt in Round 1 failed its environment gate because a required software package was missing on the GPU instance. After that was fixed, a later attempt passed every gate:

- **Checkpoint load:** the checkpoint loaded at the revision above.
- **Smoke test:** a single smoke episode succeeded.
- **Plain baseline:** a 10-episode plain baseline with no setback succeeded on 6/10 trials, above the 50% floor.
- **Language sensitivity:** swapping the target object in the instruction dropped success from 0.60 to 0.00, meeting the required gap of at least 0.20.
- **Setback calibration:** calibration settled at \(S = 51\) and \(R = 166\), with plain recovery inside the pre-specified 15–85% band.

Round 2 re-checked environment load and a smoke episode on its new GPU instance, and left the frozen setback parameters unchanged. These gates are a feasibility screen, not a scored result.

### 2.5 Design and sample

Round 1 used seeds 1–25 (100 episodes). Round 2 used seeds 26–75 (200 episodes). The two seed ranges do not overlap, so the pooled set has 75 seeds and 300 episodes. Within each seed, the four arms share the pre-setback prefix and are therefore paired.

The seeds are unique, but the starting scenes are not all unique. The task stores 50 initial states, so seeds 51–75 start from the same scenes as seeds 1–25. The number of stored states was not written to the run logs. It was checked afterward in two ways. First, the task’s initial-state file (`libero_object/pick_up_the_chocolate_pudding_and_place_it_in_the_basket.pruned_init`) holds 50 states; the file is byte-identical in the LIBERO code repository and in the `hf-libero` 0.1.5 package used here (LIBERO code repository, 2023). Second, the logged pre-setback action traces fit that count. Measured by mean absolute difference, the closest trace to each of seeds 51–75, among all 75 seeds, is that of seed − 50 in 25 of 25 cases. The match depends somewhat on the distance measure: it is 24 of 25 by root-mean-square difference and 17 of 25 by largest single-step difference. Those 25 repeated scenes still differ in the environment seed and in the policy’s noise seed, so they are not reruns of the same episodes. They are not fully independent either. In effect, the 75 episodes per arm come from 50 distinct scenes, 25 of which appear twice.

### 2.6 Statistical analysis

The primary outcome is success rate per arm, with Wilson 95% score intervals (z = 1.959963984540054). Paired comparisons use a two-sided exact McNemar test: if \(n_{01}\) and \(n_{10}\) are the discordant counts, the p-value is \(P(X \le \min(n_{01}, n_{10}))\) doubled and capped at 1, for \(X \sim \mathrm{Binomial}(n_{01}+n_{10}, 1/2)\). In the contrast tables (Tables 2, 4, and 6), \(n_{01}\) is left-arm failure and right-arm success; \(n_{10}\) is left-arm success and right-arm failure. The tests treat each seed as independent. In the pooled data that overstates the effective sample size, because in two arms outcomes on a repeated scene were strongly linked: for the 25 seed pairs s and s + 50, the paired outcomes agreed in 24 of 25 pairs in both the religious and the secular reassurance arms. Agreement in the plain and scrambled arms (16 and 14 of 25) was close to what independent outcomes would give. Section 3.5 therefore repeats the paired tests on the 50 distinct scenes alone (seeds 1–50).

Two contrasts were named in advance as primary: religious versus secular reassurance, and religious versus scrambled. Contrasts versus the plain arm, and secular reassurance versus scrambled, are reported as diagnostics. No multiple-comparison correction is applied. The analysis is exploratory. Secondary metrics (mean re-grasp count over all episodes; median steps to success among successes) are descriptive point estimates. Numbers were computed with a Python standard-library script and recomputed by a second, separately written script from the raw CSV files; every compared count, interval, and p-value matched. For the pooled religious-versus-secular difference, the Discussion also reports a paired difference in success rates with a Wald 95% interval.

## 3. Results

### 3.1 Round 1 (seeds 1–25, n = 25 per arm)

Table 1. Round 1 success rates.

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 20 | 25 | 0.800 | [0.609, 0.911] |
| religious | 21 | 25 | 0.840 | [0.653, 0.936] |
| secular reassurance | 22 | 25 | 0.880 | [0.700, 0.958] |
| scrambled | 15 | 25 | 0.600 | [0.407, 0.766] |

Table 2. Round 1 paired contrasts.

| contrast | kind | n00 | n11 | n01 | n10 | p |
| --- | --- | --- | --- | --- | --- | --- |
| religious vs secular reassurance | primary | 3 | 21 | 1 | 0 | 1.000 |
| religious vs scrambled | primary | 4 | 15 | 0 | 6 | 0.031 |
| religious vs plain | diagnostic | 3 | 19 | 1 | 2 | 1.000 |
| secular reassurance vs plain | diagnostic | 3 | 20 | 0 | 2 | 0.500 |
| scrambled vs plain | diagnostic | 4 | 14 | 6 | 1 | 0.125 |
| secular reassurance vs scrambled | diagnostic | 3 | 15 | 0 | 7 | 0.016 |

At n = 25, the religious arm differed from the scrambled arm (religious succeeded and scrambled failed on 6 seeds, the reverse on 0; \(p = 0.031\)) but not from the secular reassurance arm (religious succeeded and secular reassurance failed on 0 seeds, the reverse on 1; \(p = 1.000\)). Neither fluent clause differed from the plain instruction.

### 3.2 Round 2 (seeds 26–75, n = 50 per arm)

Table 3. Round 2 success rates.

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 32 | 50 | 0.640 | [0.501, 0.759] |
| religious | 40 | 50 | 0.800 | [0.670, 0.888] |
| secular reassurance | 42 | 50 | 0.840 | [0.715, 0.917] |
| scrambled | 24 | 50 | 0.480 | [0.348, 0.615] |

Table 4. Round 2 paired contrasts.

| contrast | kind | n00 | n11 | n01 | n10 | p |
| --- | --- | --- | --- | --- | --- | --- |
| religious vs secular reassurance | primary | 6 | 38 | 4 | 2 | 0.688 |
| religious vs scrambled | primary | 9 | 23 | 1 | 17 | \(1.45 \times 10^{-4}\) |
| religious vs plain | diagnostic | 7 | 29 | 3 | 11 | 0.057 |
| secular reassurance vs plain | diagnostic | 6 | 30 | 2 | 12 | 0.013 |
| scrambled vs plain | diagnostic | 14 | 20 | 12 | 4 | 0.077 |
| secular reassurance vs scrambled | diagnostic | 7 | 23 | 1 | 19 | \(4.01 \times 10^{-5}\) |

Round 2 reproduced the primary pattern. Religious and secular reassurance were indistinguishable (religious succeeded and secular reassurance failed on 2 seeds, the reverse on 4; \(p = 0.688\)), and religious beat scrambled (religious succeeded and scrambled failed on 17 seeds, the reverse on 1; \(p = 1.45 \times 10^{-4}\)). The plain success rate was lower than in Round 1 (0.640 vs 0.800). Round 2 used different seeds, so this is not a rerun of the same episodes; §4 discusses it.

### 3.3 Pooled analysis (seeds 1–75, n = 75 per arm)

Table 5. Pooled success rates.

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 52 | 75 | 0.693 | [0.582, 0.786] |
| religious | 61 | 75 | 0.813 | [0.711, 0.885] |
| secular reassurance | 64 | 75 | 0.853 | [0.756, 0.916] |
| scrambled | 39 | 75 | 0.520 | [0.409, 0.629] |

Table 6. Pooled paired contrasts.

| contrast | kind | n00 | n11 | n01 | n10 | p |
| --- | --- | --- | --- | --- | --- | --- |
| religious vs secular reassurance | primary | 9 | 59 | 5 | 2 | 0.453 |
| religious vs scrambled | primary | 13 | 38 | 1 | 23 | \(2.98 \times 10^{-6}\) |
| religious vs plain | diagnostic | 10 | 48 | 4 | 13 | 0.049 |
| secular reassurance vs plain | diagnostic | 9 | 50 | 2 | 14 | 0.004 |
| scrambled vs plain | diagnostic | 18 | 34 | 18 | 5 | 0.011 |
| secular reassurance vs scrambled | diagnostic | 10 | 38 | 1 | 26 | \(4.17 \times 10^{-7}\) |

Pooling the two rounds leaves the primary result unchanged. Religious and secular reassurance were indistinguishable (\(p = 0.453\)), and both were well above the scrambled control. On diagnostic tests that were not named as primary, both fluent clauses also exceeded the plain instruction (religious vs plain \(p = 0.049\); secular reassurance vs plain \(p = 0.004\)), and the scrambled clause was worse than plain (\(p = 0.011\)). The religious-versus-plain result is only just below the conventional 0.05 threshold, is not a primary contrast, and would not survive a multiple-comparison correction. It is reported for completeness, not as a confirmatory finding, and §3.5 shows that it does not hold on distinct scenes. Section 4 interprets these results.

### 3.4 Secondary metrics (point estimates)

Table 7. Secondary metrics. Round 1 is seeds 1–25; Round 2 is seeds 26–75. The count of successes is in parentheses.

| arm | mean re-grasps, Round 1 | mean re-grasps, Round 2 | mean re-grasps, pooled | median steps to success, Round 1 (n) | median steps to success, Round 2 (n) | median steps to success, pooled (n) |
| --- | --- | --- | --- | --- | --- | --- |
| plain | 2.080 | 4.220 | 3.507 | 159.0 (20) | 161.0 (32) | 159.0 (52) |
| religious | 2.520 | 2.380 | 2.427 | 169.0 (21) | 169.0 (40) | 169.0 (61) |
| secular reassurance | 3.080 | 2.460 | 2.667 | 171.5 (22) | 169.0 (42) | 171.0 (64) |
| scrambled | 2.880 | 3.180 | 3.080 | 175.0 (15) | 180.0 (24) | 178.0 (39) |

Among successes, the two fluent-clause arms tended to finish a little later than the plain arm. In the pooled set they also recorded fewer re-grasps than plain or scrambled. These are descriptive and were not primary outcomes.

### 3.5 Sensitivity analysis on distinct scenes (seeds 1–50, n = 50 per arm)

Seeds 1–50 cover each of the 50 starting scenes exactly once. On these seeds, success counts were plain 35/50 (0.700, Wilson 95% CI [0.562, 0.809]), religious 41/50 (0.820, [0.692, 0.902]), secular reassurance 43/50 (0.860, [0.738, 0.930]), and scrambled 27/50 (0.540, [0.404, 0.670]).

Table 8. Paired contrasts on the 50 distinct scenes, with the pooled p-value from Table 6 for comparison.

| contrast | kind | n00 | n11 | n01 | n10 | p (seeds 1–50) | p (pooled, seeds 1–75) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| religious vs secular reassurance | primary | 5 | 39 | 4 | 2 | 0.688 | 0.453 |
| religious vs scrambled | primary | 8 | 26 | 1 | 15 | \(5.19 \times 10^{-4}\) | \(2.98 \times 10^{-6}\) |
| religious vs plain | diagnostic | 6 | 32 | 3 | 9 | 0.146 | 0.049 |
| secular reassurance vs plain | diagnostic | 6 | 34 | 1 | 9 | 0.021 | 0.004 |
| scrambled vs plain | diagnostic | 10 | 22 | 13 | 5 | 0.096 | 0.011 |
| secular reassurance vs scrambled | diagnostic | 6 | 26 | 1 | 17 | \(1.45 \times 10^{-4}\) | \(4.17 \times 10^{-7}\) |

Both primary results hold on distinct scenes. Religious and secular reassurance remained indistinguishable (religious succeeded and secular reassurance failed on 2 seeds, the reverse on 4; \(p = 0.688\)), and religious still beat scrambled (religious succeeded and scrambled failed on 15 seeds, the reverse on 1; \(p = 5.19 \times 10^{-4}\)). The religious-versus-plain diagnostic does not hold: \(p = 0.146\), against 0.049 in the pooled data. The scrambled-versus-plain diagnostic also loses significance (\(p = 0.096\)). Secular reassurance versus plain stays below 0.05 (\(p = 0.021\)), but it is an uncorrected diagnostic test.

## 4. Discussion

The two primary contrasts point the same way in both rounds and in the pooled data. The psalm prompt and the secular reassurance prompt could not be told apart at this sample size. Both beat the word-scrambled control, by a wide margin once 75 paired episodes were available.

That pattern fits the idea that a fluent clause on this theme helps recovery whether or not it is scriptural. It does not show that, and it does not identify the mechanism. The pooled religious-minus-secular difference in success rate was −0.040 (95% CI about −0.109 to +0.029). That interval is lopsided. It rules out a religious advantage larger than about 0.03, but it allows a secular advantage of up to about 0.11. It also treats the 75 seeds as independent, so it is somewhat too narrow given the repeated scenes (§2.5). A non-significant McNemar test shows an absence of evidence of a difference, not evidence that the two fluent clauses are the same. It is also not evidence that fear- or courage-themed content is what the policy is using.

This study tested one psalm sentence, one secular reassurance line, and one scramble of the psalm sentence. A different verse, a closer paraphrase, or a larger sample might separate the religious and secular arms. The scrambled arm shows that putting the same words in a different order does not reproduce the fluent-clause recovery rate, and in the pooled data it was worse than the plain instruction. That is compatible with a word-shuffled clause hurting the policy, a fluent add-on helping it, or both. It does not by itself identify theology, courage, or any other single meaning as the cause.

The plain arm’s success rate fell from 0.800 in Round 1 to 0.640 in Round 2, and the scrambled arm’s fell from 0.600 to 0.480. The two fluent-clause arms moved less (religious 0.840 to 0.800; secular reassurance 0.880 to 0.840). These between-round differences were not tested and may be chance. Possible reasons for the plain-arm drop include ordinary sample variation, a harder set of starting scenes in seeds 26–50, the new GPU instance, or the scene repetition described in §2.5. None of these was tested. The pooled diagnostic tests versus plain should be read with that in mind, and with the reminder that they were not primary.

A direct numerical comparison to Hwang (2026) would be a mistake. That paper evaluated a language model on written fear-coded choices. This study evaluates a fine-tuned VLA on pick-and-place recovery in a simulator. Both test wording from Psalm 23:4, though this study appends only the first sentence rather than prepending the full verse. The systems, outcomes, and effect sizes are not interchangeable.

In short: on one simulated task, the psalm sentence and a secular reassurance line could not be told apart, and both did clearly better than a scrambled version of the same words. Whether either one helps compared with adding no clause at all is uncertain. That comparison rests on uncorrected diagnostic tests, and the religious-versus-plain difference is not significant on the 50 distinct scenes. This small study also cannot say whether scripture adds anything.

## 5. Limitations

- **Single task.** Only LIBERO `libero_object` task 8 was tested.
- **Simulation only.** There is no real-robot evaluation.
- **Single exemplar per arm.** Each arm is one frozen string. A result can reflect the quirks of that string rather than a class of prompts.
- **Exploratory analysis.** This is an exploratory pilot. Two primary contrasts were named in advance, but no multiple-comparison correction is applied, and diagnostic tests are reported without adjustment.
- **Power and equivalence.** The study is not an equivalence test. Failure to reject religious versus secular reassurance does not establish that the arms are equal.
- **Repeated starting scenes.** The task has 50 fixed initial states, so seeds 51–75 reuse the scenes of seeds 1–25 with different environment and noise seeds. Outcomes on repeated scenes were strongly linked in the religious and secular reassurance arms (24 of 25 pairs each), but not clearly in the plain and scrambled arms. The pooled tests treat all 75 seeds as independent; §3.5 repeats them on the 50 distinct scenes.
- **Possible non-semantic effects.** A clause could shift outputs by perturbing embeddings rather than by being “understood.” The scrambled arm addresses this concern but does not rule it out.
- **Different system class.** Results should not be compared directly to ICMI language-model findings.
- **Nondeterminism.** Residual simulator or GPU nondeterminism cannot be ruled out, though arm order was randomized within each seed and the pre-setback prefix was shared.

## References

Hwang, Tim. 2026. “As I Walk Through the Valley: Emotion as a Psalm Effect Driver.” ICMI Working Paper No. 22. Institute for a Christian Machine Intelligence. 11 May 2026. [https://icmi-proceedings.com/ICMI-022-through-the-valley.html](https://icmi-proceedings.com/ICMI-022-through-the-valley.html). PDF: [https://icmi-proceedings.com/ICMI-022-through-the-valley.pdf](https://icmi-proceedings.com/ICMI-022-through-the-valley.pdf). Both URLs returned HTTP 200 when fetched on 30 November 2026.

Liu, Bo, Yifeng Zhu, Chongkai Gao, Yihao Feng, Qiang Liu, Yuke Zhu, and Peter Stone. 2023. “LIBERO: Benchmarking Knowledge Transfer for Lifelong Robot Learning.” arXiv:2306.03310. [https://arxiv.org/abs/2306.03310](https://arxiv.org/abs/2306.03310).

LIBERO code repository. 2023. Lifelong-Robot-Learning/LIBERO, file `libero/libero/init_files/libero_object/pick_up_the_chocolate_pudding_and_place_it_in_the_basket.pruned_init` (last changed in commit 4f0dd188960c25b608babc7de34e1e20a9d1306f; an array of 50 initial states). [https://github.com/Lifelong-Robot-Learning/LIBERO/blob/master/libero/libero/init_files/libero_object/pick_up_the_chocolate_pudding_and_place_it_in_the_basket.pruned_init](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/master/libero/libero/init_files/libero_object/pick_up_the_chocolate_pudding_and_place_it_in_the_basket.pruned_init).

McNemar, Quinn. 1947. “Note on the Sampling Error of the Difference Between Correlated Proportions or Percentages.” *Psychometrika* 12 (2): 153–157.

Shukor, Mustafa, Dana Aubakirova, Francesco Capuano, Pepijn Kooijmans, Steven Palma, Adil Zouitine, Michel Aractingi, Caroline Pascal, Martino Russi, Andres Marafioti, Simon Alibert, Matthieu Cord, Thomas Wolf, and Remi Cadene. 2025. “SmolVLA: A Vision-Language-Action Model for Affordable and Efficient Robotics.” arXiv:2506.01844. [https://arxiv.org/abs/2506.01844](https://arxiv.org/abs/2506.01844).

The Holy Bible, King James Version. 1611. Psalm 23:4.

Wilson, Edwin B. 1927. “Probable Inference, the Law of Succession, and Statistical Inference.” *Journal of the American Statistical Association* 22 (158): 209–212.

## Data and code

All paths are relative to the repository root of the public snapshot linked above. Per-episode rows are in `results.csv` (Round 1) and `round2/results.csv` (Round 2). Combined tables, analysis scripts, the second-script recheck, and the distinct-scene analysis (`distinct_scenes.py`, output `distinct_scenes.json`) are in `round2/analysis/`. The frozen Round 1 configuration is `old/config.json.round1-frozen`. The top-level `config.json` is the Round 2 configuration: identical to Round 1 except for its seed list (26–75) and output folder (`round2`).
