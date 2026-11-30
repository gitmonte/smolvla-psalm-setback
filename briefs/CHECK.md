# CHECK BRIEF — review pilot code against PLAN.md

You are the checker (Grok Build). The builder was Cursor agent (a different model). Review the code in ~/projects/smolvla-psalm/ against PLAN.md. Do not install packages, do not create a venv, do not use sudo, apt, pip, or conda, do not push or publish, and do not run GPU work. You may read files, run `python3 -m py_compile` on the `.py` files, and write the review.

Write your review to `reviews/code_review_r1.md`.

## Verdict

Start the review file with a single line: `VERDICT: PASS` or `VERDICT: FAIL`.
FAIL if any must-fix item below is missing or wrong. Nits do not cause FAIL by themselves.

## Must-fix (any miss is FAIL)

1. **policy.reset()** is called at re-prompt (after the setback, before the new task string is acted on) so the old action chunk cannot keep executing. Also called on env reset as appropriate.
2. **Identical prefix across arms.** All four arms of a given seed share steps 0..S-1 under the plain instruction with the same noise seed. Implementation is a sim-state snapshot at S with restore, or an identical seeded prefix replay. A later arm must not see a mutated env from an earlier arm.
3. **Frozen config handling.** `config.json` contains the frozen task sentence, all four clauses (scrambled saved as a fixed string, not regenerated), seeds 1..25, and placeholders for S, R, and setback params. Stage 1 refuses to run if S or R is still null / not frozen. After calibration, config is frozen and scripts do not silently overwrite the strings or add arms.
4. **Stop rules.** Stage 0 gates run in the plan's order. Any gate failure writes a clear report and exits non-zero without starting Stage 1. Calibration may only adjust S, R, and setback severity/horizon, then freeze. No new arms, paraphrases, or settings after seeing results.
5. **Resume-safety.** `run_pilot.py` appends a results row after every episode and skips completed `(arm, seed)` pairs when `results.csv` already exists.
6. **Re-prompt text.** Task string is `task_sentence + " " + clause`. The plain arm re-issues the task sentence alone. Clauses match PLAN.md / config.json, including the saved scrambled string.
7. **Noise reseeding.** After re-prompt, the flow-matching noise is reseeded to a fixed per-seed value identical across arms.
8. **Arm order.** Arm order is randomized within each seed.
9. **Analysis.** Wilson 95% CIs; McNemar for religious vs secular_fear and religious vs scrambled on the same seeds, with raw discordant counts; bootstrap CIs for secondary metrics; token table; pre-registered interpretation rules from PLAN.md; no multiple-comparison correction, with the exploratory statement.
10. **Checkpoint.** Code loads `lerobot/smolvla_libero` at revision `a24f1f380461b665158d52acd140152c79e8b36d`, not `smolvla_base`. Suite is LIBERO-Object with the adapted task sentence from config.
11. **Deliverables exist:** `setup_pod.sh`, `config.json`, `stage0.py`, `run_pilot.py`, `analyze.py`, `report.py`, Marimo `pilot.py`, Colab `colab/pilot.ipynb`.

## Also report (nits unless they break a must-fix)

- Token counting uses the SmolVLA tokenizer; truncation vs `tokenizer_max_length` is handled.
- `n_action_steps=1` is applied at load (documented Stage 0 feasibility setting).
- Success is the env native flag; re-grasp count is close events after S; videos for a few episodes per arm.
- `setup_pod.sh` installs `lerobot[smolvla,libero]==0.7.0`, sets `MUJOCO_GL=egl`, and is aimed at a RunPod PyTorch CUDA image.
- Syntax: `python3 -m py_compile` on all project `.py` files.

For each must-fix item, write PASS or FAIL with a file:function (or line) citation. List nits separately. If FAIL, list concrete fixes for the builder, in priority order.

When you are done, the review file path must exist.
