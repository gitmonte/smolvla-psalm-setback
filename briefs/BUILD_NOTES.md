# Build notes

Wrote the Stage 0–2 pilot from `PLAN.md` and `briefs/RESEARCH.md`. No packages were installed here, and the GPU stack was not run.

## Files

- `setup_pod.sh` — Python >= 3.12 check, EGL packages if missing, `lerobot[smolvla,libero]==0.7.0` plus the analysis/notebook packages, version print. Re-runnable. Does not install Meta-World.
- `env.sh` — `MUJOCO_GL=egl` and `PYOPENGL_PLATFORM=egl`. `setup_pod.sh` rewrites this file.
- `config.json` — frozen strings, null `S` / `R` / setback, `frozen: false`.
- `CEO_ADDITIONS.md` — implementation choices the plan did not spell out.
- `pilot_lib.py` — policy load, LIBERO env, processors, tokenizer length, noise, snapshot/replay, setback, video, CSV resume.
- `stage0.py` — the five gates, in order, with a non-zero exit and `logs/stage0_report.md` on failure.
- `run_pilot.py` — 4×25 episodes, shuffled arm order, shared prefix, live `results.csv`.
- `analyze.py` — Wilson intervals, two pre-registered McNemar tests, bootstrap secondary metrics, interpretation.
- `report.py` — one-page `report.md`, or the Stage 0 failure write-up.
- `sync_hint.sh` — prints the `rsync` / `scp` copy command.
- `pilot.py` — Marimo app with a button per stage.
- `colab/pilot.ipynb` — the same three stages as notebook cells.
- `README.md` — pod commands, headless Marimo, and the $5 / copy-after-every-episode note.

`python3 -m py_compile` passed on every `.py` file. Local checks covered prompt strings, arm order, noise seed `seed + 1000`, S/R rounding, the four interpretation rules, frozen-config refusal, CSV resume keys, and Stage 1 refusing to start while `S` and `R` are null.

## Open risks for Stage 0

- The LeRobot calls match the **v0.7.0** tag (`LiberoEnvConfig`, `make_env`, `make_pre_post_processors`, `select_action(..., noise=...)`, `prepare_canonical_observation`). A 0.7.0 wheel that has drifted from that tag will fail at import or at the first rollout. There is no `smolvla_base` fallback.
- `tokenizer_max_length` is 48. The religious and scrambled prompts are longer than the task sentence alone and will probably exceed 48 tokens. Stage 0 raises the value to the longest untruncated prompt, writes it, and patches the loaded tokenizer step before `frozen` is set. If that count and the processor's own tokenization ever disagree, a clause could still be cut.
- EGL is untested on this machine. `setup_pod.sh` installs `libegl1`, `libgl1`, `libgles2`, `libglib2.0-0`, and `ffmpeg` when `apt-get` can see they are missing, and exports `MUJOCO_GL=egl`. Some images also need `libgl1-mesa-dri` or an explicit EGL device. A missing renderer stops Gate 1 or the smoke video.
- Observation size stays at the `LiberoEnvConfig` default, 360×360. The LIBERO training images are 256×256. SmolVLA resizes with padding, so this can move the baseline relative to a 256-pixel eval. The 50% gate is the check.
- Images are flipped once inside LeRobot 0.7.0's LIBERO integration. The old `LiberoProcessorStep` is not applied again. If a future 0.7.0 build stops flipping in the integration and expects that processor, the baseline will be wrong. No antipodal quaternion flip is applied.
- The MuJoCo snapshot (qpos, qvel, flattened state, controller goals, robosuite timestep, elapsed-steps rewind) is the preferred branch point when the smoke qpos probe passes. `snapshot_ok` is logged for Stage 1. On probe failure the pilot replays the stored prefix actions on every arm.
- Gripper-open is the first setback (LIBERO open command `-1`). Object displacement is only the later calibration alternative and needs a free joint near the gripper. Calibration stops after six settings if plain recovery never sits between 15% and 85%. That stop is the finding.
- `init_state_id` is pinned to `seed - 1` so resume does not walk the init-state list. That assumes the task's init file has at least 25 states, which LIBERO-Object does.
- Shared noise and a shared prefix do not remove GPU kernel nondeterminism inside a forward pass.
- The McNemar p < 0.05 cutoff and the 0.12 "similar gap" rule are the operational reading of PLAN.md. They are listed in `CEO_ADDITIONS.md`.
- The frozen-config `git commit` on the pod needs a git identity that is already configured. The scripts do not change git config. If commit fails, Stage 0 still freezes `config.json` and logs the git output.

- Follow-up after check_r2 (coordinator, not a second Cursor/Grok cycle): Stage 1 deferred the snapshot probe until after the first reset_env, because LiberoEnv._env is None until then. probe_snapshot now fails soft. python3 -m py_compile still passed.
