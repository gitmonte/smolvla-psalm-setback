#!/usr/bin/env python3
"""Stage 1: 4 arms x N seeds from config.json, shared prefix, setback, re-prompt, resume-safe CSV."""

from __future__ import annotations

import json

import pilot_lib as lib


def _refuse(cfg: dict) -> str | None:
    if not cfg.get("frozen") or cfg.get("S") is None or cfg.get("R") is None:
        return (
            "config.json is not frozen (S or R is null). "
            "Run python stage0.py before Stage 1. This script will not start the pilot."
        )
    if not cfg.get("setback") or cfg["setback"].get("type") in (None, ""):
        return "config.json is frozen but setback.type is empty. Re-run Stage 0 calibration."
    return None


def _inherit_prefix(prefix: dict, tokens: int, arm: str, seed: int) -> dict:
    return lib.result_row(
        arm,
        seed,
        bool(prefix["success"]),
        prefix["success_step"],
        0,
        tokens,
    )


def _finish(arm: str, seed: int, save_video: bool, row: dict, frames: list, norms: list):
    if save_video:
        lib.write_mp4(lib.VIDEOS / f"{arm}_seed{seed}.mp4", frames)
    return row, frames, norms


def _run_arm(stack, cfg, prefix, arm: str, seed: int, tokens: int, save_video: bool):
    task = lib.prompt_for(cfg, arm)
    step_s = int(cfg["S"])
    horizon_r = int(cfg["R"])
    setback = cfg["setback"]
    frames = list(prefix["frames"])
    if prefix["success"] or prefix["taken"] < step_s:
        return _finish(arm, seed, save_video, _inherit_prefix(prefix, tokens, arm, seed), frames, prefix["norms"])

    base_steps = prefix["taken"]
    use_snapshot = prefix["snap"] is not None and stack.snapshot_ok is True
    if use_snapshot:
        lib.restore_branch_point(stack.vec, prefix["snap"], prefix["taken"])
        obs = lib.current_obs(stack.vec)
    else:
        reason = "snapshot unavailable" if prefix["snap"] is None else "snapshot branch disabled"
        print(f"seed {seed} arm {arm}: replaying the stored prefix ({reason})")
        obs, info, frames = lib.replay_prefix(stack, seed, prefix["actions"])
        latest = stack.vec.latest
        ended = (
            lib.first_flag(latest.terminated)
            or lib.first_flag(latest.truncated)
            or lib.first_flag(latest.is_success)
        )
        if lib.success_flag(info) or ended:
            succeeded = bool(prefix["success"] or lib.success_flag(info))
            row = lib.result_row(arm, seed, succeeded, prefix["success_step"], 0, tokens)
            return _finish(arm, seed, save_video, row, frames, prefix["norms"])

    obs, _info, added, setback_success = lib.apply_setback(stack, setback)
    frames.append(lib.frame_from_obs(obs))
    base_steps += added
    if setback_success:
        row = lib.result_row(arm, seed, True, base_steps, 0, tokens)
        norms = list(prefix["norms"])
    else:
        _obs, _info, actions, norms, success, rec_step, _taken = lib.run_recovery(
            stack, obs, task, seed, horizon_r, frames
        )
        steps = base_steps + rec_step if success and rec_step is not None else None
        row = lib.result_row(arm, seed, success, steps, lib.count_regrasps(actions), tokens)
        norms = list(prefix["norms"]) + norms
    return _finish(arm, seed, save_video, row, frames, norms)


def run() -> int:
    cfg = lib.load_config()
    lib.refresh_paths(cfg)
    reason = _refuse(cfg)
    if reason:
        print(reason)
        return 1
    lib.LOGS.mkdir(parents=True, exist_ok=True)
    lib.VIDEOS.mkdir(parents=True, exist_ok=True)
    counts = {}
    token_path = lib.LOGS / "tokens.json"
    if token_path.exists():
        saved = json.loads(token_path.read_text())
        counts = {arm: int(saved["tokens"][arm]) for arm in cfg["arms"]}
    episode_length = None
    params = (cfg.get("setback") or {}).get("params") or {}
    if params.get("episode_length"):
        episode_length = int(params["episode_length"])
    stack = lib.make_stack(cfg, episode_length=episode_length)
    persisted = lib.read_snapshot_ok()
    if persisted is False:
        stack.snapshot_ok = False
        print("Stage 1: snapshot branch disabled; each arm will replay the stored prefix")
    else:
        # LiberoEnv._env is None until the first reset. Probe after reset_env, not here.
        stack.snapshot_ok = None
    try:
        if not counts:
            try:
                counts = lib.ensure_tokenizer_length(stack, cfg)
            except lib.Stage0Stop as exc:
                print(exc)
                return 1
            cfg = lib.load_config()
            reason = _refuse(cfg)
            if reason:
                print(reason)
                return 1
        else:
            for step in lib._tokenizer_steps(stack):
                step.max_length = int(cfg["tokenizer_max_length"])
        done = lib.read_done_pairs()
        task = lib.prompt_for(cfg, "plain")
        video_seeds = {int(seed) for seed in list(cfg["seeds"])[:3]}
        for seed in [int(seed) for seed in cfg["seeds"]]:
            order = lib.arm_order(seed, cfg["arms"])
            pending = [arm for arm in order if (arm, seed) not in done]
            if not pending:
                print(f"seed {seed}: all arms already in results.csv")
                continue
            order_path = lib.LOGS / "arm_order.jsonl"
            if not lib.jsonl_contains_seed(order_path, seed):
                lib.append_jsonl(order_path, {"seed": seed, "order": order})
            print(f"seed {seed} order {order}")
            prefix = lib.run_prefix(stack, task, seed, int(cfg["S"]))
            if prefix["snap"] is None and not prefix["success"] and prefix["taken"] >= int(cfg["S"]):
                print(f"seed {seed}: snapshot unavailable ({prefix['snap_error']}); replaying the prefix")
            for arm in order:
                if (arm, seed) in done:
                    continue
                row, _frames, norms = _run_arm(
                    stack,
                    cfg,
                    prefix,
                    arm,
                    seed,
                    counts[arm],
                    seed in video_seeds,
                )
                lib.append_result(row)
                lib.append_jsonl(
                    lib.LOGS / "action_norms.jsonl",
                    {"arm": arm, "seed": seed, "norms": norms},
                )
                print(
                    f"  {arm} success={row['success']} steps_to_success={row['steps_to_success']} "
                    f"regrasp={row['regrasp_count']} tokens={row['tokens']}"
                )
                done.add((arm, seed))
    finally:
        stack.close()
    print(f"Stage 1 finished. Rows are in {lib.RESULTS_PATH}")
    return 0


def main() -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
