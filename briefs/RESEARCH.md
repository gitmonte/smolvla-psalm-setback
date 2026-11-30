# Stage 0 research (verified 2026-11-29 12:58 CT, America/Chicago)

All plan links returned HTTP 200 (followed redirects).

## Current versions

- LeRobot: GitHub release and PyPI **0.7.0**. Requires Python >= 3.12. Install extras: `lerobot[smolvla,libero]==0.7.0`. The `libero` extra pulls `hf-libero>=0.1.4,<0.2.0` (Linux only) plus scipy. The `smolvla` extra pulls transformers, num2words, accelerate.
- LIBERO (as used by LeRobot 0.7.0): **hf-libero 0.1.5** on PyPI (latest in the 0.1.x range). Upstream repo https://github.com/Lifelong-Robot-Learning/LIBERO has no "latest" tagged release (releases page only). The unrelated PyPI package named `libero` is 0.1.1 and is not the one LeRobot uses.
- Meta-World: standalone latest GitHub/PyPI **3.1.1**. LeRobot 0.7.0's `metaworld` extra pins **metaworld==3.0.0**. Fallback only; this pilot uses LIBERO.
- Docs/code also referenced: https://huggingface.co/docs/lerobot/libero and https://huggingface.co/docs/lerobot

CEO addition: MuJoCo >= 3.4.0 is reported to break LIBERO-Spatial task 5 (lerobot#4390). This pilot uses LIBERO-Object, but Stage 0 should log the installed MuJoCo version.

## Checkpoint search (Hugging Face API + model cards, 2026-11-29)

Fine-tunes that load as SmolVLA on LIBERO or Meta-World:

1. **lerobot/smolvla_libero** — PICK
   - https://huggingface.co/lerobot/smolvla_libero
   - revision **a24f1f380461b665158d52acd140152c79e8b36d** (2026-10-12; LIBERO feature-metadata fix). Earlier revisions declared `smolvla_base`'s 6-D state / 3 cameras and should not be used.
   - Official LeRobot org. Trained from `lerobot/smolvla_base` on `lerobot/libero` (1,693 episodes, 40 tasks: Spatial, Object, Goal, Long). Apache-2.0. ~60k downloads.
   - Camera keys in this revision: `observation.images.camera1` and `observation.images.camera2`. State 8-D, action 7-D. Shipped `chunk_size=50`, `n_action_steps=50`, `tokenizer_max_length=48`, `control_mode=relative`, `init_states=true`.
   - Suite for this pilot: **libero_object** (same table layout, language names the grocery item). Adapted task sentence: `pick up the chocolate pudding and place it in the basket` (LIBERO-Object task index 8). Language-sensitivity swap: `pick up the milk and place it in the basket` (task index 7 wording, same scene type).
   - Reported success (not a promise for this run):
     - Paper arXiv:2506.01844 Table 2, SmolVLA 0.45B, is a **different training recipe** (VLM-only init, trained 4× longer at twice the batch size): Spatial 90, Object 96, Goal 92, Long 71, avg 87.3. Do not treat those as scores for this checkpoint.
     - Independent eval of this exact revision on `libero_spatial` (vla-evaluation-harness, lerobot 0.6.0, `chunk_size=1`, `quat_no_antipodal=true`): **85.4%** Wilson 95% CI [82.0, 88.2]. Shipped defaults (`chunk_size=50` plus antipodal quat flip): 30.0%. Same axis-angle, `chunk_size=1`: lerobot#4614 reports 82.7% on 150 episodes.
   - CEO addition (eval settings frozen before Stage 0, not after seeing pilot results): load with **`n_action_steps=1`** (keep `chunk_size=50` if the config requires n_action_steps <= chunk_size). Do not apply an antipodal quaternion flip; use LeRobot's native LIBERO processor convention. These settings are required for the Stage 0 50% baseline to be a fair test of the checkpoint rather than a known-bad default.

2. HuggingFaceVLA/smolvla_libero — runner-up
   - https://huggingface.co/HuggingFaceVLA/smolvla_libero
   - revision 6721902bc4d61e50a3bfdb11dfb4cb626f05d102 (2025-09-17). Official VLA org; staff linked it in lerobot#1316. ~25k downloads. Camera keys `observation.images.image` / `image2`. Shipped `n_action_steps=1` already. No `train_config.json` on the Hub. Community eval (issue #3264, lerobot 0.5.1): object 93%, goal 81%, spatial 63%, long 56% (settings may be suboptimal; pre-metadata-fix). Not picked, because the LeRobot org revision is newer and has a documented reproduction.

3. lerobot/smolvla_metaworld — official Meta-World fallback
   - https://huggingface.co/lerobot/smolvla_metaworld
   - revision 8d82bdf3487776404e5e863f585c9d5210b96d14 (2026-10-12). Trained on `lerobot/metaworld_mt50`. Default train_config task `metaworld-push-v2`. One camera. Paper 0.45B Meta-World: easy 82.5, medium 41.8, hard 45.0, very hard 60.0, avg 57.3 (again, possibly a different recipe). Not picked: LIBERO has natural-language task sentences and a same-scene object swap, which this pilot needs.

4. jadechoghari/smolvla_metaworld — earlier staff suggestion (2025-10-05), 189 downloads. Not picked.
5. msv6/smolvla_metaworld_20k — single-image input, 9 downloads. Not picked.

Single-task community LIBERO finetunes (e.g. k1000dai/smolvla-libero-pick-up-the-black-bowl-20k) were not used; the official multi-task LIBERO checkpoint is the right fit for the language-sensitivity gate.

**Stage 0 checkpoint gate: a fine-tune exists and is the pick above. This is not a stop.** Loading still has to succeed on the pod.

## Implementation notes for the builder (LeRobot 0.7.0)

- `SmolVLAPolicy.reset()` clears `_queues[ACTION]`. The plan requires calling it at re-prompt so the old action chunk does not keep executing.
- `select_action(batch, noise=...)` accepts an optional noise tensor. `sample_actions` draws `sample_noise((bsize, chunk_size, max_action_dim), device)` when noise is None. For identical post-setback noise across arms, build that tensor from a per-seed generator (identical for every arm of that seed) and pass it in, or seed the generator the policy uses immediately before the first post-setback chunk.
- Language is tokenized by `TokenizerProcessorStep` with `max_length=config.tokenizer_max_length` (shipped 48) and `pad_language_to` (this checkpoint: `max_length`). CEO addition: before any episode, count tokens for every arm's full prompt with the SmolVLA tokenizer. If any arm would be truncated, raise `tokenizer_max_length` just enough to fit, write the new value into `config.json`, and log it. A truncated clause would make the pilot uninterpretable.
- LIBERO observations go through LeRobot's LIBERO processor (eef pos + axis-angle + gripper qpos; images flipped 180°). Follow official `lerobot-eval` / processor pipelines; do not invent a new observation path. You may need a rename map between env keys (`observation.images.image` / `image2`) and this checkpoint's `camera1` / `camera2`.
- Env: `env.type=libero`, `env.task=libero_object`, restrict to the chocolate-pudding task id. `control_mode=relative`. `init_states=true`. Horizon for object/spatial/goal in LeRobot is typically 280 steps.
- Success: the environment's native success flag.
- Prefix identity: prefer a MuJoCo/robosuite state snapshot at step S (qpos, qvel, and whatever else is needed for a bit-identical restore) and branch all four arms from it. If a reliable snapshot API is not reachable through the LeRobot wrapper, fall back to replaying the identical seeded prefix. Do not rely on "same seed alone" after a previous arm has already stepped the env.
- Setback: sim-side only (force gripper open, or displace the grasped object by a fixed offset). Calibrate so plain-arm recovery is in 15–85%, then freeze S, R, and setback parameters in `config.json`.
- Headless render: `export MUJOCO_GL=egl` (and EGL libs on the pod).
- Resume: append one results row after every episode; skip completed `(arm, seed)` pairs; do not rerun them.
- Do not use `lerobot/smolvla_base` zero-shot.
