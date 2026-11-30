# FIX BRIEF r1 — must-fix from reviews/code_review_r1.md

Grok Build verdict: FAIL. One must-fix failed (identical prefix / episode clock). The other ten must-fix items passed. Do not reopen them. Do not install packages, do not create a venv, do not use sudo/apt/pip/conda, do not push or publish, and do not run GPU work. Do not change the frozen strings in `config.json` (task sentence, clauses, seeds, checkpoint). You may edit Python and briefly update `CEO_ADDITIONS.md` / `briefs/BUILD_NOTES.md`.

Read `reviews/code_review_r1.md` first. Then fix only what is listed below. Use clear names and small functions, without leaning on comments.

## Must-fix (required)

Later arms do not actually branch from the env at step S.

`restore_state` writes MuJoCo physics back, but LeRobot 0.7.0 `LocalVectorEnv` (`src/lerobot/sim/local_vector_env.py`) only zeros `_elapsed_steps` inside `reset()`. It truncates when `_elapsed_steps[i] >= _max_steps[i]`, and it will not step an env whose `_last.done` is true until the next `reset()`. Stage 0 sizes `episode_length` to one arm (`S + R + open_steps + 1`). After arm 1 uses that budget, arm 2's next `vec.step` truncates and later steps are no-ops, so the re-prompt never runs. `replay_prefix` does `reset_env` and is currently used only when `capture_state` raises.

Required behavior:

1. Every arm must start from the env at step S, including the episode clock, before `apply_setback`.
2. Keep the snapshot path only if it also restores the wrapper clock and the inner env timestep with the physics. In `capture_state` / `restore_state` (or immediately after restore in `_run_arm`):
   - set `vec._elapsed_steps` back to the prefix length (`prefix["taken"]`, which is S when the prefix completed)
   - clear done / truncated / terminated / success on `vec._last` so `LocalVectorEnv.step` will actually step
   - save and restore the inner LIBERO/robosuite `timestep` (default horizon is 1000; a MuJoCo flatten does not store it)
3. If the Stage 0 snapshot probe fails, or a restore cannot rewind the clock, Stage 1 must use `replay_prefix` for every arm of that seed (or every seed). Do not keep a bad snapshot just because `capture_state` did not throw. Persist Stage 0's `snapshot_ok` (for example in `logs/calibration.json` or `logs/stage0_status.json`) and honor it in Stage 1; Stage 1 may also re-probe.
4. After the clock is rewound to S on every arm, the current one-arm `episode_length` of `S + R + open_steps + 1` is the correct cap. Do not silently enlarge it to cover four arms in one unreset episode.

The simplest correct alternative, if a complete snapshot restore is not reliable, is to call `replay_prefix` for every arm. That path already resets the env and replays the stored prefix actions.

## Nits to fix if cheap (do not let these block the must-fix)

- `apply_setback` should return the number of steps actually taken, not the requested `open_steps`, when the step loop breaks early.
- `_commit_frozen` should commit only `config.json` (e.g. `git commit -- config.json` after adding that file), not whatever else is staged.
- A resumed seed should not append a second `arm_order.jsonl` line if that seed already has one. Write the order once per seed.

When finished, run `python3 -m py_compile` on every project `.py` file and list what you changed in `briefs/FIX_NOTES_r1.md`.
