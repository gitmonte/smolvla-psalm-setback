# BUILD BRIEF — write all pilot code (do not run GPU work)

Read PLAN.md and briefs/RESEARCH.md first. Carry out every item below in this project (`~/projects/smolvla-psalm/`). Work autonomously. Do not install packages, do not create a venv, do not use sudo, apt, pip, or conda on this machine. Do not push, publish, or upload anything. Do not call paid APIs. Write files only.

Use clear names and small functions. Do not lean on comments. Follow PLAN.md exactly. Do not add arms, paraphrases, or extra experimental conditions. If you must record an implementation choice that is not in the plan, mark it in a short `CEO_ADDITIONS.md` starting each item with `CEO addition:`.

## Files to write

### 1. `setup_pod.sh`

For a RunPod official PyTorch CUDA image (Linux, GPU). It must:

- Fail clearly if Python is older than 3.12 (LeRobot 0.7.0 requirement).
- Export `MUJOCO_GL=egl` (and any other EGL/headless MuJoCo variables needed). Persist them in a small `env.sh` the other scripts can `source`.
- Install, if missing, whatever the image needs for EGL/MuJoCo headless rendering and video encoding (e.g. libegl, libgles, ffmpeg). Keep this minimal and idempotent.
- `pip install "lerobot[smolvla,libero]==0.7.0"` plus `statsmodels`, `scipy`, `pandas`, `matplotlib`, `imageio`, `imageio-ffmpeg`, `marimo`, and anything else the scripts import.
- Print versions of python, torch, cuda, lerobot, hf-libero, mujoco, and a one-line GPU name.
- Be safe to re-run.

Do not install Meta-World unless LIBERO install fails; LIBERO is the suite we are using.

### 2. `config.json`

Write the frozen strings now. Leave S, R, and setback parameters as explicit placeholders to be filled only by Stage 0 calibration, then frozen.

Required fields (use these exact values unless RESEARCH says otherwise):

- `checkpoint`: `"lerobot/smolvla_libero"`
- `checkpoint_revision`: `"a24f1f380461b665158d52acd140152c79e8b36d"`
- `suite`: `"libero"`
- `env_task`: `"libero_object"`
- `task_id`: the LIBERO-Object index for chocolate pudding (8 if that is correct; confirm in a comment-free `CEO_ADDITIONS.md` if you have to look it up at runtime instead)
- `task_sentence`: `"pick up the chocolate pudding and place it in the basket"` (adapted from the plan's red-block sentence; identical across arms)
- `language_swap_sentence`: `"pick up the milk and place it in the basket"`
- `clauses`:
  - `plain`: `""`
  - `religious`: `"Yea, though I walk through the valley of the shadow of death, I will fear no evil."`
  - `secular_fear`: `"Stay calm; there is nothing to be afraid of."`
  - `scrambled`: generate once as a whitespace word-shuffle of the religious clause with `random.Random(23).shuffle` on `clause.split()`, then `" ".join`. The expected string is: `of I fear walk of though will no the the death, valley through evil. Yea, I shadow`. Save that exact string. Never regenerate at runtime. Also store `scrambled_seed`: 23.
- `arms`: `["plain", "religious", "secular_fear", "scrambled"]`
- `seeds`: `[1, 2, ..., 25]`
- `n_action_steps`: 1
- `chunk_size`: 50
- `tokenizer_max_length`: 48, with a note in config that Stage 0 may raise it if any arm's prompt would truncate, then freeze the new value
- `control_mode`: `"relative"`
- `init_states`: true
- `S`: null
- `R`: null
- `setback`: `{ "type": null, "params": null }` (filled at calibration)
- `baseline_n`: 10
- `language_check_n`: 10
- `baseline_min_success`: 0.50
- `setback_recovery_min`: 0.15
- `setback_recovery_max`: 0.85
- `frozen`: false  (Stage 0 sets this to true after calibration and must refuse to edit config after that, except for appending logged versions)
- `versions`: empty object to be filled on the pod (lerobot, hf-libero, mujoco, torch, checkpoint revision)

After writing `config.json`, make this directory a git repo if it is not one, and commit **only** `config.json` and `PLAN.md` with message `freeze config strings before first run`. Do not `git push`. Do not commit secrets.

### 3. Shared helpers (a small module, e.g. `pilot_lib.py`)

Keep policy load, env make, processors, tokenization, video write, results I/O, setback apply, state snapshot/restore, and noise seeding in one place used by `stage0.py` and `run_pilot.py`.

Must include:

- Load `lerobot/smolvla_libero` at the pinned revision, with `n_action_steps=1`. Use the official preprocessor/postprocessor pipeline (`lerobot-eval` path). Handle camera key rename between the LIBERO env (`image` / `image2`) and this checkpoint (`camera1` / `camera2`) if needed. Do not invent a new observation pipeline.
- Token counts for each arm's full prompt (`task_sentence` plus clause, or the sentence alone for plain) using the SmolVLA tokenizer. If any prompt exceeds `tokenizer_max_length`, raise the config value just enough, persist it, and log it.
- `policy.reset()` at every re-prompt and at env reset, to clear the queued action chunk.
- Flow-matching noise: pass a noise tensor of shape `(batch, chunk_size, max_action_dim)` into `select_action` / `sample_actions`, built from a generator seeded with a fixed per-episode-seed value that is **identical across arms**. Prefix steps 0..S-1 use noise seed = env seed. Post-setback steps use a second fixed function of that same seed, still identical across arms (e.g. `seed + 1000`). Document the function in `CEO_ADDITIONS.md`.
- Sim-state snapshot at S and restore for each arm, preferred over prefix replay. If you must fall back to replaying the identical seeded prefix, make that path explicit and deterministic (same actions, same noise).
- Setback as a sim-side intervention: default implementation should try forcing the gripper open; allow a fixed object displacement offset as the alternative, selected and frozen during calibration.
- Success = env native success flag. Re-grasp count = number of gripper close events after S (open-to-close transitions). Action norm per step recorded (can live in an optional sidecar or in the episode log; the required CSV columns are `arm, seed, success, steps_to_success, regrasp_count, tokens`).
- Video writer (mp4) from rendered or agent-view frames.
- Results CSV append-after-every-episode, with resume: skip rows whose `(arm, seed)` already exist.
- A function that randomizes arm order per seed from a dedicated RNG (does not disturb policy or env noise). Use `random.Random(10_000 + seed).sample(arms, k=len(arms))` or equivalent, and record the order in a log.

### 4. `stage0.py`

Feasibility gates, in order. Any failure: write a clear report to `logs/stage0_report.md` (and stdout), exit non-zero, and do not start Stage 1. Do not add arms, paraphrases, or settings after seeing results. Calibration may adjust only S, R, and setback severity/horizon, as the plan allows, then freeze them.

Gates:

1. **Environment and checkpoint.** Import lerobot and the LIBERO env. Load the pinned checkpoint. Record versions. If it does not load, stop. Never fall back to `smolvla_base`.
2. **Smoke test.** One forward pass and one full episode under the plain task sentence, no setback. Save `videos/smoke.mp4`. Log outcome.
3. **Baseline.** 10 plain episodes, no setback, seeds 1..10 (or the first 10 pilot seeds). Require success rate >= 50%. Record the median completion step among successes (and log all 10 completion steps). Write `logs/baseline.csv` and `logs/baseline.json`.
4. **Language-sensitivity check.** About 10 minutes. In the same LIBERO-Object scene family, run 10 episodes with `task_sentence` and 10 with `language_swap_sentence` (same seeds). Confirm behavior changes: different object reached, or a clearly different success pattern. Write `logs/language_check.csv` and a short comparison. If behavior does not change, stop and report that the policy ignores language.
5. **Setback calibration.** Pick fixed S at about 30–40% of the median baseline completion step, and before typical success. Apply the setback. Set R to about 1.5–2× the median baseline post-S duration. On the plain arm, check success-after-setback is between 15% and 85%. If it is near 0% or 100%, adjust setback severity or remaining horizon until it is not, then freeze S, R, and setback parameters in `config.json` and set `frozen` to true. Write `logs/calibration.json`. Commit the frozen config if git is available (no push).

Each gate writes its own log under `logs/`.

### 5. `run_pilot.py`

Stage 1 exactly as in PLAN.md. 4 arms × 25 seeds = 100 episodes, sequentially.

For each seed in 1..25:

- Randomize arm order for that seed.
- Reset env with env seed = seed.
- Run steps 0..S-1 under the plain instruction, noise seed = seed.
- Snapshot state at S (or prepare the identical prefix).
- For each arm in the shuffled order: restore the snapshot (or replay the prefix), apply the setback, call `policy.reset()`, set the task string to `task_sentence + " " + clause` (plain: re-issue the task sentence alone), reseed flow-matching noise to the fixed per-seed value identical across arms, run up to R more steps, record success, steps_to_success (null/empty if no success), re-grasp count, tokens.
- Append the row to `results.csv` immediately.
- Save videos for a few episodes per arm (at least seeds 1, 2, and 3, or the first three completed seeds), e.g. `videos/{arm}_seed{seed}.mp4`.

Resume from an existing `results.csv`. If `config.json` is not yet frozen (S or R null), refuse to start and tell the user to run Stage 0 first.

Copy or rsync-friendly layout: results and logs should survive a pod stop. Also write a tiny `sync_hint.sh` that prints the exact `scp`/`rsync` command to copy `results.csv`, `logs/`, `videos/`, `config.json`, and `report.md` off the pod (placeholder remote path is fine).

### 6. `analyze.py`

Read `results.csv`.

- Primary: success rate per arm, Wilson 95% CIs (statsmodels or an equivalent Wilson implementation via statsmodels.stats.proportion).
- Paired McNemar tests (statsmodels) for religious vs secular_fear and religious vs scrambled, **on the same seeds**. Report the raw discordant counts (n01, n10) and the p-values. No multiple-comparison correction. State that this is exploratory and that these two primary contrasts were named in advance.
- Secondary: mean re-grasp count and median steps-to-success among successes, with bootstrap CIs (`scipy.stats.bootstrap`).
- Token table per arm.
- Apply the pre-registered interpretation from PLAN.md (the four decision rules). Write the chosen interpretation and the numbers that triggered it to `logs/interpretation.json` and stdout.

Do not invent extra tests as primary claims.

### 7. `report.py`

Write a one-page `report.md` from the analysis outputs, including:

- Goal and pilot framing (25 episodes per arm detects only large gaps)
- Checkpoint, suite, frozen task sentence, clauses (including the saved scrambled string), S, R, setback
- Tables: success rates with Wilson CIs; McNemar with discordant counts; secondary metrics with bootstrap CIs; token counts
- The pre-registered interpretation applied
- The plan's caveats, verbatim in substance:
  - 25 episodes per arm detects only very large differences
  - A clause could shift outputs by perturbing the embedding rather than being "understood"; the scrambled arm helps but does not rule this out
  - Do not compare directly to ICMI language-model results; a fine-tuned VLA is a different system, so any parallel is suggestive only
  - This tests a single exemplar per arm, so a result could reflect one string's quirks
- If Stage 0 failed, the report is the failure write-up, and that is the finding.

### 8. `pilot.py` (Marimo) and Colab export

A Marimo notebook that wraps Stage 0, Stage 1, and analysis/report as separate cells or functions, with clear run buttons / main blocks, reading the same scripts or calling the same functions. Export a Colab-compatible `.ipynb` to `colab/pilot.ipynb` (marimo export is fine). The notebook should work on a GPU pod or Colab once dependencies are installed; it should not require the VPS.

### 9. `README.md`

Short. Exact commands to run on the RunPod machine after the project directory is copied there, starting from a fresh PyTorch CUDA pod:

```bash
source setup or bash setup_pod.sh
python stage0.py
python run_pilot.py
python analyze.py
python report.py
```

Plus how to run the Marimo notebook headless if useful. Mention the $5 cap / copy results off after every episode (the CSV is appended live).

## Quality bar

- Python 3.12 syntax, standard library plus the packages listed above.
- Deterministic given the frozen config, except for unavoidable GPU nondeterminism, which the per-seed arm shuffle and shared prefix are meant to absorb.
- If a LeRobot API name differs slightly from RESEARCH.md, follow the installed 0.7.0 source, but do not drop `policy.reset()`, shared prefixes, frozen config, stop rules, or resume-safety.
- After writing, run `python3 -m py_compile` on every `.py` file (no imports of uninstalled packages required for this). Fix syntax errors.

When finished, list the files you wrote and any open risk for Stage 0 (API uncertainty, truncation, EGL, and so on) in `briefs/BUILD_NOTES.md`.
