# FIX r1 — changes

Addresses the sole must-fix from `reviews/code_review_r1.md`: later arms now branch from the env at step **S** with the vector-env episode clock and robosuite `timestep` restored, not only MuJoCo physics.

## `pilot_lib.py`

- `capture_state` now records robosuite `timestep` and `LocalVectorEnv._elapsed_steps[0]`.
- `restore_state` restores inner `timestep` when present in the snap.
- Added `rewind_vec_clock` (sets `_elapsed_steps`, clears `_LastStep` done flags, snapshots).
- Added `restore_branch_point` = physics restore + clock rewind to `prefix["taken"]`.
- Added `read_snapshot_ok`, `snapshot_branch_ok`, `jsonl_contains_seed`.
- `apply_setback` returns the number of gripper-open steps actually taken.

## `run_pilot.py`

- Loads persisted `snapshot_ok`, re-probes once when Stage 0 did not forbid snapshots; uses `restore_branch_point` only when probing passes; otherwise replays prefix on every arm.
- Skips duplicate `arm_order.jsonl` lines on resume.

## `stage0.py`

- `gate_smoke.json`, `calibration.json`, and `stage0_status.json` include `snapshot_ok`.
- `_commit_frozen` commits only `config.json` (`git commit -- config.json`).

## Docs

- `CEO_ADDITIONS.md` and `briefs/BUILD_NOTES.md` — snapshot/clock behavior and `snapshot_ok` persistence.

## Verify

`python3 -m py_compile` passed on `analyze.py`, `pilot.py`, `pilot_lib.py`, `report.py`, `run_pilot.py`, `stage0.py`.
## Follow-up after check_r2

Grok Build r2 failed because Stage 1 probed immediately after make_stack, before reset, which raises AttributeError on LiberoEnv._env. The coordinator deferred the probe to maybe_decide_snapshot() after reset_env in run_prefix, and made probe_snapshot fail soft. This was not sent through a second Cursor + Grok cycle.
