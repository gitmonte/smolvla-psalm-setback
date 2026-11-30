VERDICT: PASS

Scoped re-check of the coordinator follow-up after `reviews/code_review_r2.md`. No packages were installed and no GPU work was run. `python3 -m py_compile` passed on `analyze.py`, `pilot.py`, `pilot_lib.py`, `report.py`, `run_pilot.py`, and `stage0.py`. LeRobot 0.7.0 behavior cited below is from the `v0.7.0` tag (`src/lerobot/sim/local_vector_env.py`, `src/lerobot/sim/integrations/libero.py`).

## Must-fix

### 1. Probe after first reset_env — PASS

`run` (`run_pilot.py:101`) builds the stack and then only reads the persisted flag. When `read_snapshot_ok` (`pilot_lib.py:174`) is `False`, it sets `stack.snapshot_ok = False` (`run_pilot.py:103`) and does not probe. Otherwise it sets `stack.snapshot_ok = None` (`run_pilot.py:108`) and leaves the probe for later. Nothing between `make_stack` and the seed loop calls `probe_snapshot` or `snapshot_branch_ok`.

The first probe is `run_prefix` (`pilot_lib.py:1030`): `reset_env`, then `maybe_decide_snapshot`. `maybe_decide_snapshot` (`pilot_lib.py:1019`) returns immediately when `snapshot_ok` is already set, so a persisted `false` never probes and `_run_arm` (`run_pilot.py:49`) takes `replay_prefix` for every arm. When the flag is still `None`, it calls `snapshot_branch_ok` only after that reset, once `LiberoEnv._env` exists.

### 2. probe_snapshot fail-soft — PASS

`probe_snapshot` (`pilot_lib.py:762`) wraps capture, the qpos write, `forward`, restore, and the second capture in `except Exception` and returns `False`. `snapshot_branch_ok` (`pilot_lib.py:193`) catches any exception from that call, prints it, and returns `False`. `maybe_decide_snapshot` (`pilot_lib.py:1022`) stores that `False` and does not raise. `_run_arm` (`run_pilot.py:49`) then uses `replay_prefix` for every arm. The call sits inside `run`'s `try`/`finally` (`run_pilot.py:109`), so the stack is still closed. The qpos `allclose` sits after `probe_snapshot`'s own `try`; `snapshot_branch_ok` still catches a comparison error and returns `False`, so Stage 1 does not abort.

### 3. Arms 2–4 still rewind physics + clock + timestep — PASS

`run` (`run_pilot.py:140`) calls `_run_arm` once per arm of the seed. For a snapshot seed, `_run_arm` (`run_pilot.py:49`) calls `restore_branch_point(stack.vec, prefix["snap"], prefix["taken"])` before `apply_setback` (`run_pilot.py:68`) on every arm, including arms after the first. There is no first-arm-only guard.

`restore_branch_point` (`pilot_lib.py:741`) calls `restore_state` then `rewind_vec_clock`. `restore_state` (`pilot_lib.py:718`) writes MuJoCo state (`set_state_from_flattened`, or `qpos`/`qvel`/`act`, then `forward`) and `_write_timestep` (`pilot_lib.py:736`) puts the saved value back on the inner robosuite env (`_robosuite_env`, `pilot_lib.py:635`, which is `OffScreenRenderEnv.env` when that attribute exists). `rewind_vec_clock` (`pilot_lib.py:652`) sets `vec._elapsed_steps[:] = prefix["taken"]` and replaces `vec._last[0]` with `terminated=False`, `truncated=False`, and `is_success=False`. In LeRobot 0.7.0, `_LastStep.done` is the property `terminated or truncated`, so that clear makes `LocalVectorEnv.step` step the env again. `_fit_horizon` (`stage0.py:193`) is still one arm's cap, `S + R + open_steps + 1`, which matches because every snapshot arm rewinds before setback and recovery.

## Also checked

Stage 0 Gate 1 calls `ensure_tokenizer_length` (`stage0.py:238`, `pilot_lib.py:408`) before `frozen` is set. It raises `tokenizer_max_length` to the longest arm prompt, and aborts if the config is already frozen and a prompt does not fit (`pilot_lib.py:416`).
