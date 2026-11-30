#!/usr/bin/env python3
"""Stage 0 feasibility gates. A failed gate writes logs/stage0_report.md and exits non-zero."""

from __future__ import annotations

import json
import math
import statistics
import subprocess
import traceback

import pilot_lib as lib

ROOT = lib.ROOT
LOGS = lib.LOGS


def _status(status: str, **payload) -> None:
    body = {"status": status, **payload}
    lib.write_json(LOGS / "stage0_status.json", body)


def _fail(gate: str, message: str) -> int:
    text = "\n".join(
        [
            "status: failed",
            "",
            f"# Stage 0 stopped at {gate}",
            "",
            message.strip(),
            "",
            "This failure is the finding. Do not add arms, paraphrases, or settings.",
            "",
        ]
    )
    path = LOGS / "stage0_report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    _status("failed", gate=gate, message=message)
    print(text)
    return 1


def _median(steps: list[int]) -> float:
    return float(statistics.median(steps))


def _rate(rows: list[dict]) -> float:
    if not rows:
        return 0.0
    return sum(int(row["success"]) for row in rows) / len(rows)


def _episode_row(seed: int, episode: lib.EpisodeLog, **extra) -> dict:
    row = {
        "seed": int(seed),
        "success": int(episode.success),
        "steps_to_success": "" if episode.steps_to_success is None else int(episode.steps_to_success),
        "nearest_object": episode.nearest,
        "steps": episode.steps,
    }
    row.update(extra)
    return row


def _write_csv(path: Path, rows: list[dict]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys()) if rows else ["seed"]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _plain_rows(stack, cfg, seeds, max_steps, sentence_name: str, sentence: str) -> list[dict]:
    rows = []
    for seed in seeds:
        print(f"{sentence_name} seed {seed}")
        episode = lib.run_single(stack, task=sentence, seed=seed, max_steps=max_steps)
        rows.append(_episode_row(seed, episode, sentence=sentence_name))
        print(f"  success={episode.success} steps_to_success={episode.steps_to_success}")
    return rows


def _setback_rows(stack, cfg, seeds, max_steps, step_s, horizon_r, setback) -> list[dict]:
    rows = []
    task = lib.prompt_for(cfg, "plain")
    for seed in seeds:
        print(f"calibration plain seed {seed} S={step_s} R={horizon_r} setback={setback['type']}")
        episode = lib.run_single(
            stack,
            task=task,
            seed=seed,
            max_steps=max_steps,
            setback=setback,
            step_s=step_s,
            horizon_r=horizon_r,
        )
        rows.append(_episode_row(seed, episode))
        print(f"  success={episode.success} steps_to_success={episode.steps_to_success}")
    return rows


def _choose_s(median_step: float) -> int:
    if median_step <= 1:
        raise lib.Stage0Stop(
            "baseline",
            f"median completion step is {median_step}, so S cannot sit before typical success",
        )
    raw = int(round(0.35 * median_step))
    low = max(1, math.ceil(0.30 * median_step - 1e-9))
    high = max(low, math.floor(0.40 * median_step + 1e-9))
    step_s = min(max(raw, low), high)
    if step_s >= median_step:
        step_s = max(1, int(median_step) - 1)
    return int(step_s)


def _initial_r(median_step: float, step_s: int) -> int:
    post = max(1.0, median_step - step_s)
    return max(1, int(round(1.75 * post)))


def _harden(setback: dict) -> dict | None:
    kind = setback["type"]
    params = dict(setback["params"])
    if kind == "gripper_open":
        steps = int(params["open_steps"])
        if steps < 40:
            params["open_steps"] = min(40, steps + max(4, steps // 2))
            return {"type": kind, "params": params}
        return {"type": "object_displacement", "params": {"offset": [0.08, 0.0, 0.04]}}
    offset = list(params["offset"])
    if offset[0] < 0.15:
        return {"type": kind, "params": {"offset": [0.15, 0.0, 0.06]}}
    return None


def _ease(setback: dict, horizon_r: int, post: float) -> tuple[dict, int] | None:
    kind = setback["type"]
    params = dict(setback["params"])
    cap = max(horizon_r, int(round(2.5 * post)))
    if kind == "gripper_open" and int(params["open_steps"]) > 2:
        params["open_steps"] = max(2, int(params["open_steps"]) - max(2, int(params["open_steps"]) // 3))
        return {"type": kind, "params": params}, horizon_r
    if horizon_r < cap:
        return setback, min(cap, horizon_r + max(1, int(round(0.25 * post))))
    return None


def _setting_key(setback: dict, horizon_r: int) -> str:
    return json.dumps({"R": horizon_r, "setback": setback}, sort_keys=True)


def _commit_frozen() -> str:
    try:
        probe = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return "git is not available; skipped the frozen-config commit"
    if probe.returncode != 0:
        return "not a git repo; skipped the frozen-config commit"
    subprocess.run(["git", "add", "--", "config.json"], cwd=ROOT, check=False)
    result = subprocess.run(
        ["git", "commit", "-m", "freeze calibrated S, R, and setback", "--", "config.json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    message = (result.stdout or result.stderr or "").strip()
    return message or f"git commit exit {result.returncode}"


def _apply_tokenizer(stack, cfg: dict) -> None:
    length = int(cfg["tokenizer_max_length"])
    for step in lib._tokenizer_steps(stack):
        step.max_length = length
    stack.policy.config.tokenizer_max_length = length


def _fit_horizon(stack, step_s: int, horizon_r: int, setback: dict, cfg: dict) -> tuple[lib.Stack, dict]:
    open_steps = 0
    if setback["type"] == "gripper_open":
        open_steps = int(setback["params"]["open_steps"])
    needed = step_s + horizon_r + open_steps + 1
    limit = lib.max_episode_steps(stack)
    if needed <= limit:
        return stack, setback
    print(f"Rebuilding env with episode_length={needed} so R is not clipped by the {limit}-step cap")
    stack.close()
    params = dict(setback["params"])
    params["episode_length"] = needed
    setback = {"type": setback["type"], "params": params}
    rebuilt = lib.make_stack(cfg, episode_length=needed)
    _apply_tokenizer(rebuilt, cfg)
    return rebuilt, setback


def run(confirm_env: bool = False) -> int:
    global LOGS
    cfg = lib.load_config()
    lib.refresh_paths(cfg)
    LOGS = lib.LOGS
    LOGS.mkdir(parents=True, exist_ok=True)
    lib.VIDEOS.mkdir(parents=True, exist_ok=True)
    if cfg.get("frozen") and not confirm_env:
        lib.record_versions()
        print("config.json is already frozen. Stage 0 will not edit S, R, or the setback.")
        print("Re-run with --confirm-env to execute gates 1-2 only without changing S, R, or the setback.")
        _status("passed", message="already frozen")
        return 0

    holder: dict = {}
    try:
        if cfg.get("frozen") and confirm_env:
            print("config.json is frozen. Running gates 1-2 only; S, R, and the setback stay unchanged.")
            return _run_gates(cfg, holder, max_gate=2)
        return _run_gates(cfg, holder)
    finally:
        stack = holder.get("stack")
        if stack is not None:
            stack.close()


def _run_gates(cfg: dict, holder: dict, max_gate: int = 5) -> int:
    print("Gate 1: environment and checkpoint")
    try:
        stack = lib.make_stack(cfg)
        holder["stack"] = stack
    except lib.Stage0Stop:
        raise
    except Exception as exc:
        raise lib.Stage0Stop("environment", f"checkpoint or LIBERO env failed to load: {exc}") from exc
    versions = lib.package_versions()
    versions["checkpoint_revision"] = cfg["checkpoint_revision"]
    cfg = lib.record_versions(versions)
    counts = lib.ensure_tokenizer_length(stack, cfg)
    cfg = lib.load_config()
    lib.write_json(
        LOGS / "gate_env.json",
        {
            "checkpoint": cfg["checkpoint"],
            "checkpoint_revision": cfg["checkpoint_revision"],
            "versions": cfg["versions"],
            "tokens": counts,
            "rename_map": stack.rename_map,
            "n_action_steps": stack.policy.config.n_action_steps,
            "chunk_size": stack.chunk_size,
            "max_action_dim": stack.max_action_dim,
            "device": stack.device,
        },
    )
    print(json.dumps(cfg["versions"], indent=2))

    max_steps = lib.max_episode_steps(stack)
    task = lib.prompt_for(cfg, "plain")
    print("Gate 2: smoke test")
    smoke_seed = int(cfg["seeds"][0])
    obs, _info = lib.reset_env(stack, smoke_seed)
    noise = lib.NoiseSource(smoke_seed, stack.chunk_size, stack.max_action_dim, stack.device)
    action = lib.select_env_action(stack, lib.prepare_batch(stack, obs, task), noise.draw())
    if action.shape[-1] != 7:
        raise lib.Stage0Stop("smoke", f"forward pass returned shape {tuple(action.shape)}")
    snapshot_note = "not probed"
    try:
        obs, _r, _t, _u, _i, stepped = lib.policy_step(stack, obs, task, noise)
        ok = lib.probe_snapshot(stack.vec)
        snapshot_note = "roundtrip matched qpos" if ok else "roundtrip mismatched; replay fallback will be used"
        stack.snapshot_ok = ok
        del stepped
    except Exception as exc:
        snapshot_note = f"snapshot probe failed ({exc}); replay fallback will be used"
        stack.snapshot_ok = False
    episode = lib.run_single(
        stack,
        task=task,
        seed=smoke_seed,
        max_steps=max_steps,
        video_path=lib.VIDEOS / "smoke.mp4",
    )
    lib.write_json(
        LOGS / "gate_smoke.json",
        {
            "forward_action_norm": lib.action_norm(action),
            "success": episode.success,
            "steps_to_success": episode.steps_to_success,
            "video": "videos/smoke.mp4",
            "snapshot": snapshot_note,
            "snapshot_ok": bool(stack.snapshot_ok),
        },
    )
    print(f"Smoke episode success={episode.success} video=videos/smoke.mp4")
    if max_gate <= 2:
        _status(
            "passed",
            message="gates 1-2 only; frozen S, R, and setback were not changed",
            S=cfg.get("S"),
            R=cfg.get("R"),
            setback=cfg.get("setback"),
            snapshot_ok=bool(getattr(stack, "snapshot_ok", None)),
        )
        print("Gates 1-2 finished. Frozen S, R, and the setback were not changed.")
        return 0

    print("Gate 3: baseline")
    n_base = int(cfg["baseline_n"])
    seeds = [int(seed) for seed in cfg["seeds"][:n_base]]
    rows = _plain_rows(stack, cfg, seeds, max_steps, "plain", task)
    _write_csv(LOGS / "baseline.csv", rows)
    successes = [int(row["steps_to_success"]) for row in rows if row["success"] and row["steps_to_success"] != ""]
    rate = _rate(rows)
    baseline = {
        "seeds": seeds,
        "success_rate": rate,
        "successes": sum(int(row["success"]) for row in rows),
        "n": len(rows),
        "completion_steps": [row["steps_to_success"] for row in rows],
        "median_completion_step": _median(successes) if successes else None,
        "minimum_success": cfg["baseline_min_success"],
    }
    lib.write_json(LOGS / "baseline.json", baseline)
    print(f"Baseline success {baseline['successes']}/{baseline['n']} = {rate:.2f}")
    if rate < float(cfg["baseline_min_success"]):
        raise lib.Stage0Stop(
            "baseline",
            f"plain success rate {rate:.2f} is below {cfg['baseline_min_success']}. "
            f"Completion steps: {baseline['completion_steps']}.",
        )
    median_step = float(baseline["median_completion_step"])
    step_s = _choose_s(median_step)
    horizon_r = _initial_r(median_step, step_s)
    post = max(1.0, median_step - step_s)

    print("Gate 4: language-sensitivity check")
    n_lang = int(cfg["language_check_n"])
    lang_seeds = [int(seed) for seed in cfg["seeds"][:n_lang]]
    task_rows = _plain_rows(stack, cfg, lang_seeds, max_steps, "task", cfg["task_sentence"])
    swap_rows = _plain_rows(stack, cfg, lang_seeds, max_steps, "swap", cfg["language_swap_sentence"])
    lang_rows = task_rows + swap_rows
    _write_csv(LOGS / "language_check.csv", lang_rows)
    task_rate = _rate(task_rows)
    swap_rate = _rate(swap_rows)
    paired = []
    for left, right in zip(task_rows, swap_rows):
        a, b = left["nearest_object"], right["nearest_object"]
        usable = a and b and not str(a).startswith("unavailable") and not str(b).startswith("unavailable")
        paired.append({"seed": left["seed"], "task": a, "swap": b, "usable": usable, "differs": usable and a != b})
    usable_pairs = [item for item in paired if item["usable"]]
    object_fraction = (
        sum(1 for item in usable_pairs if item["differs"]) / len(usable_pairs) if usable_pairs else 0.0
    )
    gap = abs(task_rate - swap_rate)
    changed = gap >= 0.20 or object_fraction >= 0.50
    comparison = {
        "task_success_rate": task_rate,
        "swap_success_rate": swap_rate,
        "absolute_success_gap": gap,
        "nearest_object_differ_fraction": object_fraction,
        "usable_pairs": len(usable_pairs),
        "pairs": paired,
        "behavior_changed": changed,
        "rule": "pass if absolute success gap >= 0.20 or nearest object differs on at least half of usable pairs",
    }
    lib.write_json(LOGS / "language_check.json", comparison)
    (LOGS / "language_check.md").write_text(
        "\n".join(
            [
                "# Language-sensitivity check",
                "",
                f"Task sentence success {task_rate:.2f} on seeds {lang_seeds}.",
                f"Swap sentence success {swap_rate:.2f} on the same seeds.",
                f"Absolute gap {gap:.2f}. Nearest-object differ fraction {object_fraction:.2f} "
                f"over {len(usable_pairs)} usable pairs.",
                f"Behavior changed: {changed}.",
                "",
            ]
        )
    )
    if not changed:
        raise lib.Stage0Stop(
            "language",
            "the policy shows no language-sensitive behavior. "
            f"Task success {task_rate:.2f}, swap success {swap_rate:.2f}, "
            f"nearest-object differ fraction {object_fraction:.2f}. "
            "Stop: the policy ignores language.",
        )

    print("Gate 5: setback calibration")
    setback = {"type": "gripper_open", "params": {"open_steps": 10, "gripper_action": lib.GRIPPER_OPEN}}
    attempts = []
    chosen = None
    seen = set()
    low = float(cfg["setback_recovery_min"])
    high = float(cfg["setback_recovery_max"])
    for attempt in range(1, 7):
        stack, setback = _fit_horizon(stack, step_s, horizon_r, setback, cfg)
        holder["stack"] = stack
        key = _setting_key(setback, horizon_r)
        if key in seen:
            break
        seen.add(key)
        rows = _setback_rows(stack, cfg, seeds, lib.max_episode_steps(stack), step_s, horizon_r, setback)
        rate = _rate(rows)
        record = {
            "attempt": attempt,
            "S": step_s,
            "R": horizon_r,
            "setback": setback,
            "success_rate": rate,
            "rows": rows,
        }
        attempts.append(record)
        print(f"Calibration attempt {attempt}: success {rate:.2f}")
        if low <= rate <= high:
            chosen = record
            break
        if rate > high:
            nxt = _harden(setback)
            if nxt is None or _setting_key(nxt, horizon_r) in seen:
                break
            setback = nxt
            continue
        eased = _ease(setback, horizon_r, post)
        if eased is None or _setting_key(eased[0], eased[1]) in seen:
            break
        setback, horizon_r = eased

    lib.write_json(
        LOGS / "calibration.json",
        {
            "median_completion_step": median_step,
            "S": step_s,
            "initial_R": _initial_r(median_step, step_s),
            "attempts": attempts,
            "chosen": chosen,
            "snapshot_ok": bool(stack.snapshot_ok),
        },
    )
    if chosen is None:
        raise lib.Stage0Stop(
            "setback",
            "plain recovery stayed outside "
            f"[{low:.2f}, {high:.2f}] after {len(attempts)} adjustments. "
            "S, R, and the setback were not frozen.",
        )

    frozen_setback = chosen["setback"]

    def mutate(loaded: dict) -> dict:
        loaded = dict(loaded)
        loaded["S"] = int(chosen["S"])
        loaded["R"] = int(chosen["R"])
        loaded["setback"] = frozen_setback
        loaded["frozen"] = True
        return loaded

    cfg = lib.update_config(mutate)
    commit_note = _commit_frozen()
    text = "\n".join(
        [
            "status: passed",
            "",
            "# Stage 0 passed",
            "",
            f"Baseline success {baseline['successes']}/{baseline['n']} "
            f"(median completion step {median_step}).",
            f"Language check gap {gap:.2f}, nearest-object differ fraction {object_fraction:.2f}.",
            f"Froze S={cfg['S']}, R={cfg['R']}, setback={json.dumps(cfg['setback'])}.",
            f"Git: {commit_note}",
            "",
        ]
    )
    (LOGS / "stage0_report.md").write_text(text)
    _status("passed", S=cfg["S"], R=cfg["R"], setback=cfg["setback"], snapshot_ok=bool(stack.snapshot_ok))
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    confirm_env = "--confirm-env" in args
    try:
        return run(confirm_env=confirm_env)
    except lib.Stage0Stop as exc:
        return _fail(exc.gate, exc.message + "\n\n" + traceback.format_exc())
    except Exception as exc:
        return _fail("unexpected", f"{type(exc).__name__}: {exc}\n\n" + traceback.format_exc())


if __name__ == "__main__":
    raise SystemExit(main())
