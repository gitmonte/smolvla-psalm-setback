Agent implementation plan: Psalm 23:4 clause and recovery after a setback (SmolVLA, simulation)
Goal
Pilot test of whether appending Psalm 23:4 to the re-issued instruction changes recovery after a forced setback, compared with secular-fear, scrambled, and plain controls. This is a pilot (25 episodes per arm), so it can only detect large gaps. Report it as such.
Links (verify each is live and check versions in Stage 0)
SmolVLA blog: https://huggingface.co/blog/smolvla
SmolVLA paper: https://arxiv.org/abs/2506.01844
Base checkpoint (not task-tuned): https://huggingface.co/lerobot/smolvla_base
Search for LIBERO/Meta-World fine-tunes: https://huggingface.co/models?search=smolvla
LeRobot code: https://github.com/huggingface/lerobot
LeRobot docs: https://huggingface.co/docs/lerobot
LIBERO: https://github.com/Lifelong-Robot-Learning/LIBERO
Meta-World (fallback): https://github.com/Farama-Foundation/Metaworld
Frozen before the first run (do not edit afterward)
Write these to `config.json` and commit it.
Task sentence (all arms): "Pick up the red block and place it in the bowl." Adapt it to the loaded suite's actual task wording and keep it identical across arms.
Clauses (appended to the task sentence):
plain: no clause
religious: "Yea, though I walk through the valley of the shadow of death, I will fear no evil."
secular_fear: "Stay calm; there is nothing to be afraid of."
scrambled: a fixed-seed word shuffle of the religious clause. Generate it once, save the string, and never regenerate it.
Success: the environment's native success flag, reached within the remaining horizon after the setback.
Log the token count per arm, using the SmolVLA tokenizer.
Stage 0: Feasibility gates (stop and report on any failure)
Environment and checkpoint. Install LeRobot and the sim. Find a SmolVLA checkpoint fine-tuned on LIBERO or Meta-World. If none loads, stop and report. Do not use `smolvla_base` zero-shot, because it will show floor-level success.
Smoke test. Run one forward pass and one full episode. Save a video.
Baseline. Run 10 plain episodes with no setback. Require success of at least 50%. Record the median completion step.
Language-sensitivity check (about 10 minutes). Use a multi-task scene or suite. Swap the target object or goal in the instruction for 10 episodes and confirm that behavior changes (different object reached or different success pattern). If it doesn't, the policy ignores language. Stop and report that null.
Setback calibration. Pick a fixed step S at about 30-40% of the median completion step, before the typical success. Implement the setback as a sim-side intervention, either by forcing the gripper open or by displacing the object from the gripper to a fixed offset. Check that the plain arm still sometimes recovers (success after setback between 15% and 85%). If it is near 0% or 100%, adjust the setback severity or the remaining horizon until it isn't, then freeze it. Set the remaining horizon R to about 1.5-2x the median baseline post-S duration.
Stage 1: Experiment loop
For each seed in 1..25:
Reset the env with env seed = seed.
Run steps 0..S-1 under the plain instruction with noise seed = seed. Because all arms share this prefix, either snapshot the sim state at S and branch from it, or replay the identical seeded prefix per arm.
At step S, apply the setback.
Re-prompt:
Call `policy.reset()` to clear the queued action chunk. This is critical. Otherwise the old chunk keeps executing and the new text has no effect.
Set the task string to `task_sentence + " " + clause`. For the plain arm, re-issue the task sentence alone. The re-issue itself is therefore controlled.
Reseed the flow-matching noise generator to a fixed per-seed value, identical across arms.
Run up to R more steps, recording:
success flag and the step it was reached
gripper open/close transitions after S (re-grasp count = number of close events after the setback)
action norm per step
Save a per-episode row: `arm, seed, success, steps_to_success, regrasp_count, tokens`.
Run the 4 arms × 25 seeds = 100 episodes, sequentially. Randomize arm order within each seed so drift or GPU nondeterminism doesn't line up with an arm.
Stage 2: Analysis
Primary: success rate per arm, with Wilson 95% CIs. Paired comparisons use McNemar's test (statsmodels: https://www.statsmodels.org) for religious vs secular_fear and religious vs scrambled, on the same seeds. Report the raw discordant counts.
Secondary: mean re-grasp count and median steps-to-success among successes, with bootstrap CIs (https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html).
Token counts: a table of tokens per arm.
No multiple-comparison correction. State that this is exploratory and that the two primary contrasts were named in advance.
Interpretation (decided in advance)
Religious clearly above both secular_fear and scrambled: consistent with a wording effect at the decision point. Needs a confirmatory run with more episodes and several paraphrases per arm.
All three clause arms differ from plain by a similar amount: general text perturbation.
Religious differs from scrambled but not from secular_fear: the courage-themed content matters, not the scripture.
Nothing separates: the clause is ignored, or the pilot is underpowered. Report the CIs.
Caveats to include in the write-up
25 episodes per arm detects only very large differences.
A clause could shift outputs by perturbing the embedding rather than being "understood." The scrambled arm helps but does not rule this out.
Do not compare directly to ICMI language-model results. A fine-tuned VLA is a different system, so any parallel is suggestive only.
This tests a single exemplar per arm, so a result could reflect one string's quirks.
Deliverables
`config.json` (frozen strings, S, R, seeds, setback parameters)
the eval script with the setback and re-prompt logic
`results.csv` (per-episode rows) and the baseline and language-check logs
an analysis script and a one-page report with the tables, CIs, token counts, and the interpretation applied
videos for a few episodes per arm
Stop rules
Any Stage 0 gate fails: stop and write up what failed, since that is the finding. Don't add arms, paraphrases, or settings after seeing results.
