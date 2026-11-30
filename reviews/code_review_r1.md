VERDICT: FAIL

Reviewed against PLAN.md (and the frozen strings in `config.json`). No packages were installed and no GPU work was run. `python3 -m py_compile` passed on all six project `.py` files (Python 3.14.4). LeRobot 0.7.0 behavior cited below is from the `v0.7.0` tag (`src/lerobot/sim/local_vector_env.py`, `src/lerobot/sim/integrations/libero.py`).

## Must-fix

### 1. policy.reset() at re-prompt — PASS

`pilot_lib.reset_policy` (`pilot_lib.py:432`) calls `stack.policy.reset()` and also resets the pre/post processors. Stage 1 calls it after the setback and before any action under the new task string: `run_pilot._run_arm` (`run_pilot.py:66`) applies the setback, then `pilot_lib.run_recovery` (`pilot_lib.py:972`) calls `reset_policy` before `run_until`. Env reset does the same: `reset_env` (`pilot_lib.py:453`) calls `reset_policy` before `vec.reset`. Calibration episodes do the same in `run_single` (`pilot_lib.py:886`).

### 2. Identical prefix across arms — FAIL

The prefix itself is shared. `run_pilot.run` (`run_pilot.py:126`) calls `pilot_lib.run_prefix` once per seed under the plain prompt with `NoiseSource(seed)` (`pilot_lib.py:924`). Each arm is supposed to branch from that state.

The branch does not. `restore_state` (`pilot_lib.py:632`) writes MuJoCo `qpos`/`qvel`/`act` (or a flattened `set_state_from_flattened`), restores OSC `goal_pos`/`goal_ori`, and `_refresh_cached_obs` (`pilot_lib.py:653`) replaces `vec._last[0]`. It never rewinds the vector env's episode clock.

In LeRobot 0.7.0, `LocalVectorEnv` (what `make_env` returns for this in-process LIBERO stack):

- zeros `_elapsed_steps` only inside `reset()`
- truncates when `_elapsed_steps[i] >= _max_steps[i]`
- does not step an env whose `_last.done` is true until the next `reset()`
- does not autoreset

`_max_steps` is the suite cap (280 for `libero_object`) or, after `_fit_horizon` (`stage0.py:189`), `S + R + open_steps + 1`. That cap is one arm's budget. `capture_state` (`pilot_lib.py:594`) succeeds whenever the sim is up, so Stage 1 takes the snapshot path (`run_pilot.py:49`) and does not use `replay_prefix`.

After arm 1 spends the horizon, `_elapsed_steps` sits at the cap. Arm 2's `restore_state` puts the physics back at S and clears `done` (a new `_LastStep` defaults `terminated`/`truncated` to false) but leaves the clock. The next `vec.step` increments it, truncates, and every later `step` is a no-op. Recovery under the re-prompt does not run. Arms that finish early still leave a shorter remaining horizon for the arms after them. The inner LIBERO `OffScreenRenderEnv` timestep (default horizon 1000, `ignore_done=False`) is also left advanced; a MuJoCo flatten does not store it.

`replay_prefix` (`pilot_lib.py:952`) is the path that actually resets the env and replays the stored actions. It runs only when `prefix["snap"]` is `None`.

A later arm therefore sees the earlier arm's episode clock and done-state, not the env at step S.

### 3. Frozen config handling — PASS

`config.json` has the adapted task sentence, all four clauses, `scrambled_seed` 23, seeds `1..25`, `S: null`, `R: null`, and `setback.type` / `params` null. The scrambled string is the saved result of `random.Random(23).shuffle` on the religious clause split on whitespace. Nothing in the Python regenerates it.

`run_pilot._refuse` (`run_pilot.py:11`) returns exit code 1 when `frozen` is false or `S` or `R` is null, and also when `setback.type` is empty. `pilot_lib.save_config` (`pilot_lib.py:92`) refuses every frozen-config change except `versions`. Calibration's `mutate` (`stage0.py:437`) writes only `S`, `R`, `setback`, and `frozen: true`.

### 4. Stop rules — PASS

`stage0._run_gates` runs the five gates in PLAN.md order: environment and checkpoint (`stage0.py:227`), smoke (`stage0.py:258`), baseline (`stage0.py:294`), language-sensitivity (`stage0.py:323`), setback calibration (`stage0.py:377`). `Stage0Stop` and any other exception go through `main` to `_fail` (`stage0.py:23`), which writes `logs/stage0_report.md`, records `logs/stage0_status.json`, prints the report, and returns 1. `stage0.py` does not call `run_pilot`. With `frozen` still false, `run_pilot._refuse` also refuses Stage 1.

`S` is chosen once from the baseline median (`_choose_s`, `stage0.py:106`) and is not moved inside the calibration loop. The loop only changes gripper-open length, switches to a fixed object offset, or grows `R` (`_harden` / `_ease`, `stage0.py:126` and `stage0.py:141`), then freezes. No code adds arms or paraphrases after results.

### 5. Resume-safety — PASS

`pilot_lib.append_result` (`pilot_lib.py:142`) appends one CSV row and `fsync`s. `run_pilot.run` (`run_pilot.py:141`) calls it at the end of each arm, before the next arm. `read_done_pairs` (`pilot_lib.py:131`) loads completed `(arm, seed)` pairs, and both the seed loop and the arm loop skip those pairs (`run_pilot.py:120` and `run_pilot.py:130`).

### 6. Re-prompt text — PASS

`pilot_lib.prompt_for` (`pilot_lib.py:115`) returns `task_sentence` for the plain arm and `f"{sentence} {clause}"` otherwise. `run_prefix` uses the plain prompt (`run_pilot.py:116`). `run_recovery` is called with `prompt_for(cfg, arm)` (`run_pilot.py:40` and `run_pilot.py:73`). Clauses in `config.json` match PLAN.md, including the saved scrambled string `of I fear walk of though will no the the death, valley through evil. Yea, I shadow`.

### 7. Noise reseeding — PASS

`post_noise_seed` (`pilot_lib.py:127`) is `seed + 1000`. `run_recovery` (`pilot_lib.py:973`) builds a new `NoiseSource` with that seed on every arm, after `reset_policy` and before the recovery steps. `NoiseSource` (`pilot_lib.py:407`) is a CPU `torch.Generator` whose `draw` is shape `(1, chunk_size, max_action_dim)` and is passed as `noise=` to `select_action` (`pilot_lib.py:477`). Prefix steps use `NoiseSource(seed)` once, so the prefix draw sequence is the same for every arm.

### 8. Arm order — PASS

`pilot_lib.arm_order` (`pilot_lib.py:123`) is `random.Random(10_000 + seed).sample(arms, k=len(arms))`. `run_pilot.run` (`run_pilot.py:119`) shuffles inside the seed loop and runs arms in that order. The order is appended to `logs/arm_order.jsonl`.

### 9. Analysis — PASS

`analyze.wilson` (`analyze.py:48`) uses `statsmodels.stats.proportion.proportion_confint(..., method="wilson")`. `discordant` (`analyze.py:66`) pairs religious vs secular_fear and religious vs scrambled on shared seeds and keeps raw `n01` / `n10` (religious fail/success vs the comparison). `mcnemar_exact` (`analyze.py:58`) calls `statsmodels` exact McNemar. `bootstrap_ci` (`analyze.py:91`) uses `scipy.stats.bootstrap` for mean re-grasp count and median steps-to-success among successes. `token_table` (`analyze.py:144`) is one token count per arm. `decide` (`analyze.py:152`) applies the four PLAN.md rules in written order. The interpretation record and `report.py` (`report.py:119`) state that there is no multiple-comparison correction, that the analysis is exploratory, and that the two primary contrasts were named in advance. `report.py` includes the four caveats.

### 10. Checkpoint — PASS

`_policy_config` (`pilot_lib.py:247`) loads `cfg["checkpoint"]` at `cfg["checkpoint_revision"]`. Those config values are `lerobot/smolvla_libero` and `a24f1f380461b665158d52acd140152c79e8b36d`. A checkpoint path ending in `smolvla_base` raises `Stage0Stop` (`pilot_lib.py:245`). `make_stack` (`pilot_lib.py:286`) builds `LiberoEnvConfig(task=cfg["env_task"], task_ids=[cfg["task_id"]])`, which is `libero_object` task 8, and the prompts use `task_sentence` from config.

### 11. Deliverables — PASS

Present: `setup_pod.sh`, `config.json`, `stage0.py`, `run_pilot.py`, `analyze.py`, `report.py`, Marimo `pilot.py`, Colab `colab/pilot.ipynb`.

## Also checked

- Token counting uses the SmolVLA preprocessor tokenizer (`count_tokens`, `pilot_lib.py:360`). `ensure_tokenizer_length` (`pilot_lib.py:367`) counts every arm with truncation off, raises `tokenizer_max_length` to the longest prompt before `frozen` is set, and writes that length onto the tokenizer step and `policy.config`. After freeze, a prompt that still does not fit aborts instead of changing config.
- `n_action_steps` is set from config to 1 inside `_policy_config` (`pilot_lib.py:253`) before `make_policy`. Documented in `config.json` and `CEO_ADDITIONS.md`.
- Success is `info["is_success"]` from the vector env (`success_flag`, `pilot_lib.py:500`). Re-grasp count is gripper-command transitions from `<= 0` to `> 0` on recovery actions only (`count_regrasps`, `pilot_lib.py:551`). Videos are written for the first three seeds, all four arms (`run_pilot.py:117`, `videos/{arm}_seed{seed}.mp4`). Per-step action norms go to `logs/action_norms.jsonl`.
- `setup_pod.sh` targets a RunPod PyTorch CUDA image, requires Python >= 3.12, writes and sources `env.sh` with `MUJOCO_GL=egl`, and pip-installs `lerobot[smolvla,libero]==0.7.0` plus the analysis and notebook packages.
- `python3 -m py_compile` passed for `analyze.py`, `pilot.py`, `pilot_lib.py`, `report.py`, `run_pilot.py`, and `stage0.py`.

## Nits

- Stage 0's snapshot probe (`stage0.py:266`, `probe_snapshot`) is stored on the Stage 0 stack only. Stage 1 builds a new stack and never reads `snapshot_ok`. A failed qpos roundtrip still uses the snapshot whenever `capture_state` does not throw.
- `apply_setback` (`pilot_lib.py:799`) returns the requested `open_steps` even when the step loop breaks early, so `steps_to_success` can count steps the sim did not take.
- `_commit_frozen` (`stage0.py:170`) runs `git add -- config.json` and then `git commit` with no path, so other staged files are included.
- A resumed seed appends another `arm_order.jsonl` line (`run_pilot.py:124`).
- `count_tokens` adds a trailing newline and `add_special_tokens=True`. If that ever disagrees with `NewLineTaskProcessorStep` plus `TokenizerProcessorStep`, the logged count can differ from the ids the policy sees. The length check still uses the same tokenizer object.
- "Clearly above" and "a similar amount" are implemented with the thresholds in `CEO_ADDITIONS.md` (McNemar exact p < 0.05, and a 0.12 success-rate gap). The four rule texts and their order match PLAN.md.

## Fixes for the builder

1. Make every arm start from the env at step S, including the episode clock. In `restore_state` (or immediately after it in `_run_arm`), set `vec._elapsed_steps[:] = prefix["taken"]` and clear done/success on `vec._last` so `LocalVectorEnv.step` will step. Also save and restore the inner env's `timestep` (LIBERO's default horizon is 1000). Do this before `apply_setback`. The simplest correct alternative is to call `replay_prefix` for every arm: that path already `reset_env`s and replays the stored prefix actions, so `_elapsed_steps` returns to S. Keep the snapshot only if the wrapper clock and the robosuite timestep are restored with the physics.
2. If the Stage 0 snapshot probe fails, Stage 1 should use that replay path. Gating the fallback only on `capture_state` raising leaves a bad restore in place.
3. Size `episode_length` for one arm only after the clock is rewound to S on every arm. The current `S + R + open_steps + 1` cap (`stage0._fit_horizon`) makes arm 2 truncate on its first step whenever arm 1 uses the full horizon.
