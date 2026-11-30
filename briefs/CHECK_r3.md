# CHECK BRIEF r3 — coordinator follow-up only

You are the checker (Grok Build). This is a short, scoped re-check of one coordinator follow-up after reviews/code_review_r2.md. Do not re-open the rest of the plan unless a regression in this scope is required to explain a FAIL. Do not install packages, do not create a venv, do not use sudo, apt, pip, or conda, do not push or publish, and do not run GPU work. You may read files, run `python3 -m py_compile` on the `.py` files, and write the review.

Write your review to `reviews/code_review_r3.md`.

## Verdict

Start the review file with a single line: `VERDICT: PASS` or `VERDICT: FAIL`.
FAIL only if a must-fix item below is missing or wrong.

## Must-fix (this scope only)

1. **Probe after first reset_env.** Stage 1 must not call `probe_snapshot` / `snapshot_branch_ok` immediately after `make_stack`, before any `reset()`. In LeRobot 0.7.0, `LiberoEnv._env` is `None` until the first `reset()`, and a probe at that point raises `AttributeError`. The probe must run only after the first `reset_env` (for example in `maybe_decide_snapshot` from `run_prefix`). If Stage 0 persisted `snapshot_ok: false`, Stage 1 may skip the probe and use `replay_prefix` for every arm.

2. **probe_snapshot fail-soft.** `probe_snapshot` (and `snapshot_branch_ok`) must catch exceptions and return False rather than crashing Stage 1. A failed probe must take the `replay_prefix` path, not abort the run.

3. **Arms 2–4 still rewind physics + clock + timestep.** For a seed that uses the snapshot branch, every arm, including arms after the first, must call `restore_branch_point` (or equivalent) before `apply_setback`. That path must restore MuJoCo physics, set `LocalVectorEnv._elapsed_steps` back to the prefix length (`prefix["taken"]`), clear done/truncated/terminated/success on `vec._last`, and restore the inner robosuite `timestep`. The one-arm episode cap `S + R + open_steps + 1` is correct only if that rewind happens on every arm.

For each of the three items, write PASS or FAIL with a file:function (or line) citation. If FAIL, list concrete remaining fixes in priority order.

You may note in passing that Stage 0 Gate 1 already calls `ensure_tokenizer_length` to raise `tokenizer_max_length` for the longest frozen prompt before `frozen` is set (and aborts if frozen and too short). That is not a must-fix for this r3 scope unless it is missing.
