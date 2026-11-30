VERDICT: FAIL

Reviewed against PLAN.md, `reviews/code_review_r1.md`, and `briefs/FIX_r1.md`. No packages were installed and no GPU work was run. `python3 -m py_compile` passed on all six project `.py` files (Python 3.14.4). LeRobot 0.7.0 behavior cited below is from the `v0.7.0` tag (`src/lerobot/sim/local_vector_env.py`, `src/lerobot/sim/integrations/libero.py`).

## Must-fix

### 1. policy.reset() at re-prompt — PASS

`pilot_lib.reset_policy` (`pilot_lib.py:469`) calls `stack.policy.reset()` and resets the pre/post processors. `run_recovery` (`pilot_lib.py:1063`) calls it after the setback and before `run_until` under the new task string. `reset_env` (`pilot_lib.py:492`) calls it before `vec.reset`. Calibration episodes do the same in `run_single` (`pilot_lib.py:977`).

### 2. Identical prefix across arms — FAIL

The prefix is still shared, and the branch helpers now rewind the episode clock. `run` (`run_pilot.py:137`) calls `run_prefix` once per seed. `restore_branch_point` (`pilot_lib.py:737`) restores physics and then calls `rewind_vec_clock` (`pilot_lib.py:648`), which sets `vec._elapsed_steps[:] = prefix["taken"]` and replaces `vec._last[0]` with `terminated=False`, `truncated=False`, and `is_success=False`. In LeRobot 0.7.0, `_LastStep.done` is `terminated or truncated`, so that clear is enough for `LocalVectorEnv.step` to step. `restore_state` (`pilot_lib.py:732`) writes the saved robosuite `timestep`. `_run_arm` (`run_pilot.py:49`) calls `restore_branch_point` before `apply_setback` when `stack.snapshot_ok is True`. `_fit_horizon` (`stage0.py:193`) still uses one arm's cap, `S + R + open_steps + 1`. When Stage 0 stored `snapshot_ok: false`, Stage 1 skips the re-probe (`run_pilot.py:103`) and `replay_prefix` runs for every arm (`run_pilot.py:53`).

Stage 1 never reaches either branch after a passed probe. `read_snapshot_ok` (`pilot_lib.py:174`) returns the smoke-gate flag first. When that flag is true, or when no flag was written, `run` (`run_pilot.py:106`) calls `snapshot_branch_ok` → `probe_snapshot` immediately after `make_stack`, before any `reset_env`. LeRobot 0.7.0 `LiberoEnv` leaves `_env` as `None` until the first `reset()` (`_ensure_env` in `integrations/libero.py`). `capture_state` → `_sim` (`pilot_lib.py:617`) then evaluates `off.env` on `None` and raises `AttributeError`. `probe_snapshot` only catches the qpos write (`pilot_lib.py:764`). The call sits outside `run`'s `try`/`finally` (`run_pilot.py:109`), so the exception ends Stage 1 before the seed loop. `restore_branch_point` and `replay_prefix` are both unreached. Later arms do not start from the env at step S.

### 3. Frozen config handling — PASS

`config.json` has the adapted task sentence, all four clauses, `scrambled_seed` 23, seeds `1..25`, `S: null`, `R: null`, and `setback.type` / `params` null. The scrambled string is the saved result of `random.Random(23).shuffle` on the religious clause split on whitespace. Nothing in the Python regenerates it.

`run_pilot._refuse` (`run_pilot.py:11`) returns exit code 1 when `frozen` is false or `S` or `R` is null, and also when `setback.type` is empty. `pilot_lib.save_config` (`pilot_lib.py:92`) refuses every frozen-config change except `versions`. Calibration's `mutate` (`stage0.py:439`) writes only `S`, `R`, `setback`, and `frozen: true`.

### 4. Stop rules — PASS

`stage0._run_gates` runs the five gates in PLAN.md order: environment and checkpoint (`stage0.py:227`), smoke (`stage0.py:258`), baseline (`stage0.py:295`), language-sensitivity (`stage0.py:324`), setback calibration (`stage0.py:378`). `Stage0Stop` and any other exception go through `main` to `_fail` (`stage0.py:23`), which writes `logs/stage0_report.md`, records `logs/stage0_status.json`, prints the report, and returns 1. `stage0.py` does not call `run_pilot`. With `frozen` still false, `run_pilot._refuse` also refuses Stage 1.

`S` is chosen once from the baseline median (`_choose_s`, `stage0.py:106`) and is not moved inside the calibration loop. The loop only changes gripper-open length, switches to a fixed object offset, or grows `R` (`_harden` / `_ease`, `stage0.py:126` and `stage0.py:141`), then freezes. No code adds arms or paraphrases after results.

### 5. Resume-safety — PASS

`pilot_lib.append_result` (`pilot_lib.py:142`) appends one CSV row and `fsync`s. `run_pilot.run` (`run_pilot.py:152`) calls it at the end of each arm, before the next arm. `read_done_pairs` (`pilot_lib.py:131`) loads completed `(arm, seed)` pairs, and both the seed loop and the arm loop skip those pairs (`run_pilot.py:129` and `run_pilot.py:141`).

### 6. Re-prompt text — PASS

`pilot_lib.prompt_for` (`pilot_lib.py:115`) returns `task_sentence` for the plain arm and `f"{sentence} {clause}"` otherwise. `run_prefix` uses the plain prompt (`run_pilot.py:125`). `run_recovery` is called with `prompt_for(cfg, arm)` (`run_pilot.py:40` and `run_pilot.py:75`). Clauses in `config.json` match PLAN.md, including the saved scrambled string `of I fear walk of though will no the the death, valley through evil. Yea, I shadow`.

### 7. Noise reseeding — PASS

`post_noise_seed` (`pilot_lib.py:127`) is `seed + 1000`. `run_recovery` (`pilot_lib.py:1064`) builds a new `NoiseSource` with that seed on every arm, after `reset_policy` and before the recovery steps. `NoiseSource` (`pilot_lib.py:407`) is a CPU `torch.Generator` whose `draw` is shape `(1, chunk_size, max_action_dim)` and is passed as `noise=` to `select_action` (`pilot_lib.py:514`). Prefix steps use `NoiseSource(seed)` once, so the prefix draw sequence is the same for every arm.

### 8. Arm order — PASS

`pilot_lib.arm_order` (`pilot_lib.py:123`) is `random.Random(10_000 + seed).sample(arms, k=len(arms))`. `run_pilot.run` (`run_pilot.py:128`) shuffles inside the seed loop and runs arms in that order. The order is appended to `logs/arm_order.jsonl`.

### 9. Analysis — PASS

`analyze.wilson` (`analyze.py:48`) uses `statsmodels.stats.proportion.proportion_confint(..., method="wilson")`. `discordant` (`analyze.py:67`) pairs religious vs secular_fear and religious vs scrambled on shared seeds and keeps raw `n01` / `n10` (religious fail/success vs the comparison). `mcnemar_exact` (`analyze.py:58`) calls `statsmodels` exact McNemar. `bootstrap_ci` (`analyze.py:91`) uses `scipy.stats.bootstrap` for mean re-grasp count and median steps-to-success among successes. `token_table` (`analyze.py:144`) is one token count per arm. `decide` (`analyze.py:152`) applies the four PLAN.md rules in written order. The interpretation record and `report.py` (`report.py:119`) state that there is no multiple-comparison correction, that the analysis is exploratory, and that the two primary contrasts were named in advance. `report.py` includes the four caveats.

### 10. Checkpoint — PASS

`_policy_config` (`pilot_lib.py:277`) loads `cfg["checkpoint"]` at `cfg["checkpoint_revision"]`. Those config values are `lerobot/smolvla_libero` and `a24f1f380461b665158d52acd140152c79e8b36d`. A checkpoint path ending in `smolvla_base` raises `Stage0Stop` (`pilot_lib.py:282`). `make_stack` (`pilot_lib.py:323`) builds `LiberoEnvConfig(task=cfg["env_task"], task_ids=[cfg["task_id"]])`, which is `libero_object` task 8, and the prompts use `task_sentence` from config.

### 11. Deliverables — PASS

Present: `setup_pod.sh`, `config.json`, `stage0.py`, `run_pilot.py`, `analyze.py`, `report.py`, Marimo `pilot.py`, Colab `colab/pilot.ipynb`.

## Also checked

- Token counting uses the SmolVLA preprocessor tokenizer (`count_tokens`, `pilot_lib.py:397`). `ensure_tokenizer_length` (`pilot_lib.py:404`) counts every arm with truncation off, raises `tokenizer_max_length` to the longest prompt before `frozen` is set, and writes that length onto the tokenizer step and `policy.config`. After freeze, a prompt that still does not fit aborts instead of changing config.
- `n_action_steps` is set from config to 1 inside `_policy_config` (`pilot_lib.py:290`) before `make_policy`. Documented in `config.json` and `CEO_ADDITIONS.md`.
- Success is `info["is_success"]` from the vector env (`success_flag`, `pilot_lib.py:537`). Re-grasp count is gripper-command transitions from `<= 0` to `> 0` on recovery actions only (`count_regrasps`, `pilot_lib.py:588`). Videos are written for the first three seeds, all four arms (`run_pilot.py:126`, `videos/{arm}_seed{seed}.mp4`). Per-step action norms go to `logs/action_norms.jsonl`.
- `setup_pod.sh` targets a RunPod PyTorch CUDA image, requires Python >= 3.12, writes and sources `env.sh` with `MUJOCO_GL=egl`, and pip-installs `lerobot[smolvla,libero]==0.7.0` plus the analysis and notebook packages.
- `python3 -m py_compile` passed for `analyze.py`, `pilot.py`, `pilot_lib.py`, `report.py`, `run_pilot.py`, and `stage0.py`.

## Nits from FIX r1

All three requested nits are fixed.

- `apply_setback` (`pilot_lib.py:884`) increments `taken` per `vec.step` and returns `taken` when the loop breaks early.
- `_commit_frozen` (`stage0.py:170`) runs `git add -- config.json` and `git commit -m ... -- config.json`.
- `run` (`run_pilot.py:134`) appends `logs/arm_order.jsonl` only when `jsonl_contains_seed` (`pilot_lib.py:162`) does not already contain that seed.

## Fixes for the builder

1. Keep Stage 1 alive when the snapshot re-probe cannot run. `probe_snapshot` / `capture_state` must not run until `LiberoEnv._env` exists (after `reset_env`), and any exception from the re-probe must set `snapshot_ok` false and use `replay_prefix` for every arm. A passed Stage 0 `snapshot_ok` currently raises `AttributeError` in `_sim` before the first seed, so neither `restore_branch_point` nor `replay_prefix` runs. Put that probe inside the existing `try` so a failure still closes the stack.
2. Leave `restore_branch_point` and the one-arm `episode_length` of `S + R + open_steps + 1` as they are. Once an arm actually starts, that rewind matches the brief: `_elapsed_steps` returns to `prefix["taken"]`, `vec._last` done flags are cleared, and the inner `timestep` is restored before `apply_setback`.
