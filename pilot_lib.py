#!/usr/bin/env python3
"""Shared policy, env, setback, and results helpers for the SmolVLA pilot."""

from __future__ import annotations

import csv
import json
import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"


def output_dir(cfg: dict | None = None) -> Path:
    """Directory for this run's CSV, logs, videos, and report.

    If config.json sets output_dir (e.g. "round2"), use ROOT/that folder.
    Otherwise keep writing at the project root so earlier runs stay valid.
    The path must stay inside ROOT.
    """
    if cfg is None and CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text())
    rel = "."
    if cfg and cfg.get("output_dir"):
        rel = str(cfg["output_dir"])
    path = (ROOT / rel).resolve()
    if path != ROOT and ROOT not in path.parents:
        raise RuntimeError(f"output_dir {path} is outside the project root")
    return path


def refresh_paths(cfg: dict | None = None) -> Path:
    """Set RESULTS_PATH, LOGS, and VIDEOS from config output_dir."""
    global RESULTS_PATH, LOGS, VIDEOS
    out = output_dir(cfg)
    RESULTS_PATH = out / "results.csv"
    LOGS = out / "logs"
    VIDEOS = out / "videos"
    return out


RESULTS_PATH = ROOT / "results.csv"
LOGS = ROOT / "logs"
VIDEOS = ROOT / "videos"
refresh_paths()

RESULT_FIELDS = [
    "arm",
    "seed",
    "success",
    "steps_to_success",
    "regrasp_count",
    "tokens",
]

RENAME_MAP = {
    "observation.images.image": "observation.images.camera1",
    "observation.images.image2": "observation.images.camera2",
}

POST_NOISE_OFFSET = 1000
GRIPPER_OPEN = -1.0
SKIP_BODY = (
    "robot",
    "gripper",
    "world",
    "table",
    "floor",
    "mount",
    "basket",
    "bin",
    "arena",
    "base",
    "pedestal",
    "link",
    "camera",
    "eef",
    "finger",
    "panda",
)


def load_env_defaults() -> None:
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
    env_file = ROOT / "env.sh"
    if not env_file.exists():
        return
    for raw in env_file.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :]
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip().strip('"').strip("'")


load_env_defaults()


class Stage0Stop(Exception):
    def __init__(self, gate: str, message: str):
        self.gate = gate
        self.message = message
        super().__init__(f"{gate}: {message}")


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text())


def _jsonable_equal(left: Any, right: Any) -> bool:
    return left == right


def save_config(cfg: dict[str, Any]) -> None:
    disk = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else None
    if disk and disk.get("frozen"):
        changed = [key for key in cfg if key != "versions" and not _jsonable_equal(disk.get(key), cfg.get(key))]
        missing = [key for key in disk if key not in cfg and key != "versions"]
        if changed or missing:
            names = ", ".join(changed + missing)
            raise RuntimeError(f"config.json is frozen; refusing to change {names}")
        merged = dict(disk)
        merged["versions"] = cfg.get("versions", disk.get("versions", {}))
        cfg = merged
    text = json.dumps(cfg, indent=2) + "\n"
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(text)
    tmp.replace(CONFIG_PATH)


def update_config(mutator) -> dict[str, Any]:
    cfg = mutator(load_config())
    save_config(cfg)
    return cfg


def prompt_for(cfg: dict[str, Any], arm: str) -> str:
    sentence = cfg["task_sentence"]
    clause = cfg["clauses"][arm]
    if arm == "plain" or clause == "":
        return sentence
    return f"{sentence} {clause}"


def arm_order(seed: int, arms: list[str]) -> list[str]:
    return random.Random(10_000 + int(seed)).sample(list(arms), k=len(arms))


def post_noise_seed(seed: int) -> int:
    return int(seed) + POST_NOISE_OFFSET


def read_done_pairs(path: Path | None = None) -> set[tuple[str, int]]:
    path = path or RESULTS_PATH
    if not path.exists() or path.stat().st_size == 0:
        return set()
    done: set[tuple[str, int]] = set()
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("arm") and row.get("seed"):
                done.add((row["arm"], int(row["seed"])))
    return done


def append_result(row: dict[str, Any], path: Path | None = None) -> None:
    path = path or RESULTS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        writer.writerow({key: row.get(key, "") for key in RESULT_FIELDS})
        handle.flush()
        os.fsync(handle.fileno())


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(payload) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def jsonl_contains_seed(path: Path, seed: int) -> bool:
    if not path.exists():
        return False
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if int(row.get("seed", -1)) == int(seed):
            return True
    return False


def read_snapshot_ok() -> bool | None:
    smoke_path = LOGS / "gate_smoke.json"
    if smoke_path.exists():
        saved = json.loads(smoke_path.read_text())
        if "snapshot_ok" in saved:
            return bool(saved["snapshot_ok"])
    status_path = LOGS / "stage0_status.json"
    if status_path.exists():
        saved = json.loads(status_path.read_text())
        if "snapshot_ok" in saved:
            return bool(saved["snapshot_ok"])
    cal_path = LOGS / "calibration.json"
    if cal_path.exists():
        saved = json.loads(cal_path.read_text())
        if "snapshot_ok" in saved:
            return bool(saved["snapshot_ok"])
    return None


def snapshot_branch_ok(vec, persisted: bool | None) -> bool:
    if persisted is False:
        return False
    try:
        return bool(probe_snapshot(vec))
    except Exception as exc:
        print(f"snapshot probe failed ({type(exc).__name__}: {exc})")
        return False


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")


def package_versions() -> dict[str, str]:
    import importlib.metadata as metadata

    def ver(*names: str) -> str:
        for name in names:
            try:
                return metadata.version(name)
            except metadata.PackageNotFoundError:
                continue
        return "not-installed"

    versions = {
        "lerobot": ver("lerobot"),
        "hf-libero": ver("hf-libero", "libero"),
        "mujoco": ver("mujoco"),
    }
    try:
        import torch

        versions["torch"] = torch.__version__
        versions["cuda"] = str(torch.version.cuda)
        versions["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "no CUDA device"
    except Exception as exc:
        versions["torch"] = f"unavailable:{type(exc).__name__}"
    return versions


def record_versions(extra: dict[str, str] | None = None) -> dict[str, Any]:
    versions = package_versions()
    if extra:
        versions.update(extra)

    def mutate(cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = dict(cfg)
        merged = dict(cfg.get("versions") or {})
        merged.update(versions)
        cfg["versions"] = merged
        return cfg

    return update_config(mutate)


@dataclass
class Stack:
    policy: Any
    env_pre: Any
    env_post: Any
    pre: Any
    post: Any
    vec: Any
    envs: Any
    prepare: Any
    chunk_size: int
    max_action_dim: int
    device: str
    rename_map: dict[str, str]
    episode_length: int | None = None
    snapshot_ok: bool | None = None
    notes: list[str] = field(default_factory=list)

    def close(self) -> None:
        from lerobot.envs import close_envs

        close_envs(self.envs)


def _iter_steps(pipeline: Any):
    steps = getattr(pipeline, "steps", ()) or ()
    for step in steps:
        yield step
        yield from _iter_steps(step)


def _policy_config(cfg: dict[str, Any]):
    import torch
    from lerobot.configs.policies import PreTrainedConfig

    checkpoint = cfg["checkpoint"]
    if checkpoint.rstrip("/").endswith("smolvla_base"):
        raise Stage0Stop("environment", "refusing to load smolvla_base; the pilot requires lerobot/smolvla_libero")
    policy_cfg = PreTrainedConfig.from_pretrained(
        checkpoint,
        revision=cfg["checkpoint_revision"],
    )
    policy_cfg.pretrained_path = checkpoint
    policy_cfg.pretrained_revision = cfg["checkpoint_revision"]
    policy_cfg.n_action_steps = int(cfg["n_action_steps"])
    if int(policy_cfg.n_action_steps) > int(policy_cfg.chunk_size):
        raise Stage0Stop(
            "environment",
            f"n_action_steps {policy_cfg.n_action_steps} exceeds chunk_size {policy_cfg.chunk_size}",
        )
    device = str(policy_cfg.device)
    if device.startswith("cuda") and not torch.cuda.is_available():
        raise Stage0Stop(
            "environment",
            "the checkpoint requests CUDA and no CUDA device is available. "
            "This pilot does not fall back to smolvla_base or to CPU.",
        )
    return policy_cfg


def _rename_for(policy_cfg: Any) -> dict[str, str]:
    features = set(policy_cfg.input_features or {})
    if "observation.images.camera1" in features or "observation.images.camera2" in features:
        return dict(RENAME_MAP)
    return {}


def make_stack(cfg: dict[str, Any], episode_length: int | None = None) -> Stack:
    import torch
    from lerobot.envs import make_env, make_env_pre_post_processors
    from lerobot.envs.configs import LiberoEnvConfig
    from lerobot.envs.utils import prepare_canonical_observation, validate_checkpoint
    from lerobot.policies import make_policy, make_pre_post_processors
    from lerobot.processor import RenameObservationsProcessorStep, bind_relative_anchor

    policy_cfg = _policy_config(cfg)
    rename_map = _rename_for(policy_cfg)
    env_cfg = LiberoEnvConfig(
        task=cfg["env_task"],
        task_ids=[int(cfg["task_id"])],
        init_states=bool(cfg["init_states"]),
        control_mode=cfg["control_mode"],
        episode_length=episode_length,
    )
    envs = make_env(env_cfg, n_envs=1, use_async_envs=False)
    vec = envs[cfg["env_task"]][int(cfg["task_id"])]
    env_pre, env_post = make_env_pre_post_processors(env_cfg=env_cfg, policy_cfg=policy_cfg)
    descriptor = getattr(vec, "descriptor", None)
    if descriptor is not None:
        validate_checkpoint(
            descriptor,
            policy_cfg,
            rename_map,
            env_preprocessor=env_pre,
            env_postprocessor=env_post,
        )
    policy = make_policy(cfg=policy_cfg, env_cfg=env_cfg, rename_map=rename_map)
    policy.eval()
    device = str(policy.config.device)
    overrides = {
        "device_processor": {"device": device},
        "rename_observations_processor": {"rename_map": rename_map},
    }
    pre, post = make_pre_post_processors(
        policy_cfg=policy.config,
        pretrained_path=policy_cfg.pretrained_path,
        pretrained_revision=policy_cfg.pretrained_revision,
        preprocessor_overrides=overrides,
    )
    renamed = False
    for step in _iter_steps(pre):
        if isinstance(step, RenameObservationsProcessorStep):
            step.rename_map = dict(rename_map)
            renamed = True
    if rename_map and not renamed:
        raise Stage0Stop(
            "environment",
            "the SmolVLA preprocessor has no rename step, so camera1/camera2 cannot be mapped",
        )
    try:
        bind_relative_anchor(policy, pre)
    except Exception as exc:
        # n_action_steps is 1, so the action queue drains every step.
        print(f"bind_relative_anchor skipped: {exc}")
    if device.startswith("cuda"):
        torch.backends.cuda.matmul.allow_tf32 = True
    return Stack(
        policy=policy,
        env_pre=env_pre,
        env_post=env_post,
        pre=pre,
        post=post,
        vec=vec,
        envs=envs,
        prepare=prepare_canonical_observation,
        chunk_size=int(policy.config.chunk_size),
        max_action_dim=int(policy.config.max_action_dim),
        device=device,
        rename_map=rename_map,
        episode_length=episode_length,
    )


def _tokenizer_steps(stack: Stack) -> list[Any]:
    found = []
    for step in _iter_steps(stack.pre):
        if hasattr(step, "input_tokenizer") and hasattr(step, "max_length"):
            found.append(step)
    return found


def count_tokens(tokenizer: Any, text: str) -> int:
    prompt = text if text.endswith("\n") else f"{text}\n"
    encoded = tokenizer(prompt, add_special_tokens=True, truncation=False)
    ids = encoded["input_ids"]
    return len(ids)


def ensure_tokenizer_length(stack: Stack, cfg: dict[str, Any]) -> dict[str, int]:
    steps = _tokenizer_steps(stack)
    if not steps:
        raise Stage0Stop("environment", "SmolVLA preprocessor has no tokenizer step")
    tokenizer = steps[0].input_tokenizer
    counts = {arm: count_tokens(tokenizer, prompt_for(cfg, arm)) for arm in cfg["arms"]}
    needed = max(counts.values())
    current = int(cfg["tokenizer_max_length"])
    if needed > current:
        if cfg.get("frozen"):
            raise Stage0Stop(
                "environment",
                f"prompt needs {needed} tokens but frozen tokenizer_max_length is {current}",
            )

        def mutate(loaded: dict[str, Any]) -> dict[str, Any]:
            loaded = dict(loaded)
            loaded["tokenizer_max_length"] = int(needed)
            return loaded

        cfg = update_config(mutate)
        print(f"Raised tokenizer_max_length from {current} to {needed} so no arm is truncated")
    length = int(cfg["tokenizer_max_length"])
    for step in steps:
        step.max_length = length
    stack.policy.config.tokenizer_max_length = length
    write_json(LOGS / "tokens.json", {"tokenizer_max_length": length, "tokens": counts})
    return counts


def token_table(cfg: dict[str, Any], counts: dict[str, int] | None = None) -> dict[str, int]:
    if counts is not None:
        return {arm: int(counts[arm]) for arm in cfg["arms"]}
    path = LOGS / "tokens.json"
    if path.exists():
        saved = json.loads(path.read_text())
        return {arm: int(saved["tokens"][arm]) for arm in cfg["arms"]}
    return {arm: 0 for arm in cfg["arms"]}


class NoiseSource:
    """One CPU generator. Prefix seed is the env seed. Post-setback seed is seed + 1000."""

    def __init__(self, seed: int, chunk_size: int, max_action_dim: int, device: str):
        import torch

        self.torch = torch
        self.generator = torch.Generator(device="cpu")
        self.chunk_size = chunk_size
        self.max_action_dim = max_action_dim
        self.device = device
        self.reseed(seed)

    def reseed(self, seed: int) -> None:
        self.generator.manual_seed(int(seed))

    def draw(self):
        noise = self.torch.randn(
            (1, self.chunk_size, self.max_action_dim),
            generator=self.generator,
            dtype=self.torch.float32,
        )
        return noise.to(self.device)


def reset_policy(stack: Stack) -> None:
    stack.policy.reset()
    stack.pre.reset()
    stack.post.reset()


def pin_init_state(stack: Stack, seed: int) -> None:
    vec = stack.vec
    build = getattr(vec, "_build", None)
    if callable(build):
        build()
    envs = getattr(vec, "_envs", None) or []
    if not envs:
        return
    inner = envs[0]
    states = getattr(inner, "_init_states", None)
    if states is None:
        return
    inner.init_state_id = (int(seed) - 1) % len(states)


def reset_env(stack: Stack, seed: int):
    pin_init_state(stack, seed)
    reset_policy(stack)
    return stack.vec.reset(seed=int(seed))


def prepare_batch(stack: Stack, obs: dict[str, Any], task: str):
    batch = stack.prepare(obs)
    width = 1
    for value in batch.values():
        shape = getattr(value, "shape", None)
        if shape:
            width = int(shape[0])
            break
    batch["task"] = [task] * width
    batch = stack.env_pre(batch)
    return stack.pre(batch)


def select_env_action(stack: Stack, batch: dict[str, Any], noise):
    import numpy as np
    from lerobot.processor import policy_output_to_transition, transition_to_policy_action
    from lerobot.utils.constants import ACTION

    raw = stack.policy.select_action(batch, noise=noise)
    action = transition_to_policy_action(policy_output_to_transition(raw))
    action = stack.post(action)
    transition = stack.env_post({ACTION: action})
    action = transition[ACTION]
    array = action.detach().to("cpu").numpy().astype(np.float32)
    if array.ndim == 1:
        array = array[None, :]
    return array


def first_flag(value: Any) -> bool:
    if hasattr(value, "shape"):
        return bool(value.reshape(-1)[0])
    if isinstance(value, (list, tuple)):
        return bool(value[0])
    return bool(value)


def episode_done(terminated, truncated) -> bool:
    return first_flag(terminated) or first_flag(truncated)


def success_flag(info: dict[str, Any]) -> bool:
    return first_flag(info.get("is_success", False))


def frame_from_obs(obs: dict[str, Any]):
    import numpy as np

    for key in ("observation.images.image", "observation.images.camera1"):
        if key not in obs:
            continue
        image = np.asarray(obs[key])
        if image.ndim == 4:
            image = image[0]
        if image.ndim == 3 and image.shape[0] in (1, 3) and image.shape[-1] not in (1, 3):
            image = np.transpose(image, (1, 2, 0))
        if image.dtype != np.uint8:
            scale = 255.0 if float(np.max(image)) <= 1.0 else 1.0
            image = np.clip(image * scale, 0, 255).astype(np.uint8)
        return np.ascontiguousarray(image)
    return None


def write_mp4(path: Path, frames: list[Any], fps: int = 20) -> None:
    import numpy as np

    usable = [np.asarray(frame) for frame in frames if frame is not None]
    if not usable:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    height, width = usable[0].shape[:2]
    height -= height % 2
    width -= width % 2
    fixed = []
    for frame in usable:
        frame = np.ascontiguousarray(frame[:height, :width])
        if frame.shape[-1] == 4:
            frame = frame[..., :3]
        if frame.dtype != np.uint8:
            frame = np.clip(frame, 0, 255).astype(np.uint8)
        fixed.append(frame)
    import imageio.v2 as imageio

    imageio.mimwrite(path, fixed, fps=fps, codec="libx264", format="FFMPEG", quality=8)


def action_norm(action) -> float:
    import numpy as np

    return float(np.linalg.norm(np.asarray(action).reshape(-1)[:7]))


def count_regrasps(actions: list[Any]) -> int:
    import numpy as np

    previous = GRIPPER_OPEN
    count = 0
    for action in actions:
        gripper = float(np.asarray(action).reshape(-1)[-1])
        if previous <= 0.0 and gripper > 0.0:
            count += 1
        previous = gripper
    return count


def policy_step(stack: Stack, obs, task: str, noise: NoiseSource):
    action = select_env_action(stack, prepare_batch(stack, obs, task), noise.draw())
    obs, reward, terminated, truncated, info = stack.vec.step(action)
    return obs, reward, terminated, truncated, info, action


def _libero_env(vec):
    envs = getattr(vec, "_envs", None) or []
    if not envs:
        raise RuntimeError("vector env has no in-process simulator")
    return envs[0]


def _offscreen(vec):
    return _libero_env(vec)._env


def _sim(vec):
    off = _offscreen(vec)
    if getattr(off, "sim", None) is not None:
        return off.sim
    return off.env.sim


def _copy_array(value):
    import numpy as np

    return np.array(value, copy=True)


def _robosuite_env(vec):
    off = _offscreen(vec)
    inner = getattr(off, "env", None)
    return off if inner is None else inner


def _read_timestep(vec) -> int | None:
    value = getattr(_robosuite_env(vec), "timestep", None)
    return None if value is None else int(value)


def _write_timestep(vec, value: int) -> None:
    env = _robosuite_env(vec)
    if hasattr(env, "timestep"):
        env.timestep = int(value)


def rewind_vec_clock(vec, at_step: int) -> None:
    from dataclasses import replace

    value = int(at_step)
    elapsed = getattr(vec, "_elapsed_steps", None)
    if elapsed is not None:
        if hasattr(elapsed, "__len__"):
            elapsed[:] = value
        else:
            raise TypeError("vector env elapsed_steps is not writable")
    if getattr(vec, "_last", None):
        last = vec._last[0]
        vec._last[0] = replace(
            last,
            reward=0.0,
            terminated=False,
            truncated=False,
            is_success=False,
        )
        vec._snapshot()


def capture_state(vec) -> dict[str, Any]:
    sim = _sim(vec)
    data = sim.data
    snap: dict[str, Any] = {
        "qpos": _copy_array(data.qpos),
        "qvel": _copy_array(data.qvel),
    }
    elapsed = getattr(vec, "_elapsed_steps", None)
    if elapsed is not None and len(elapsed) > 0:
        snap["elapsed_steps"] = int(elapsed[0])
    timestep = _read_timestep(vec)
    if timestep is not None:
        snap["timestep"] = timestep
    if hasattr(data, "act"):
        snap["act"] = _copy_array(data.act)
    if hasattr(sim, "get_state"):
        state = sim.get_state()
        if hasattr(state, "flatten"):
            snap["flat"] = _copy_array(state.flatten())
    controllers = []
    for robot in getattr(_offscreen(vec), "robots", []) or []:
        ctrl = robot.controller
        item = {}
        for name in ("goal_pos", "goal_ori"):
            if hasattr(ctrl, name):
                item[name] = _copy_array(getattr(ctrl, name))
        controllers.append(item)
    snap["controllers"] = controllers
    return snap


def _assign(target, value) -> None:
    import numpy as np

    value = np.asarray(value)
    try:
        target[:] = value
        return
    except Exception:
        pass
    flat = target.reshape(-1)
    flat[:] = value.reshape(-1)


def restore_state(vec, snap: dict[str, Any]) -> None:
    sim = _sim(vec)
    restored = False
    if "flat" in snap and hasattr(sim, "set_state_from_flattened"):
        sim.set_state_from_flattened(snap["flat"])
        restored = True
    if not restored:
        _assign(sim.data.qpos, snap["qpos"])
        _assign(sim.data.qvel, snap["qvel"])
        if "act" in snap and hasattr(sim.data, "act"):
            _assign(sim.data.act, snap["act"])
    if hasattr(sim, "forward"):
        sim.forward()
    robots = getattr(_offscreen(vec), "robots", []) or []
    for robot, saved in zip(robots, snap.get("controllers") or []):
        ctrl = robot.controller
        for name, value in saved.items():
            setattr(ctrl, name, _copy_array(value))
    if "timestep" in snap:
        _write_timestep(vec, int(snap["timestep"]))
    _refresh_cached_obs(vec)


def restore_branch_point(vec, snap: dict[str, Any], at_step: int) -> None:
    restore_state(vec, snap)
    rewind_vec_clock(vec, at_step)


def _refresh_cached_obs(vec) -> None:
    inner = _libero_env(vec)
    raw = inner._format_raw_obs(inner._env.env._get_observations())
    canon = vec._canonical_observation(raw)
    last_cls = type(vec._last[0])
    vec._last[0] = last_cls(obs=canon)
    vec._snapshot()


def current_obs(vec):
    latest = getattr(vec, "latest", None)
    if latest is None:
        raise RuntimeError("environment has no observation yet")
    return latest.obs


def probe_snapshot(vec) -> bool:
    import numpy as np

    try:
        before = capture_state(vec)
        qpos = _copy_array(_sim(vec).data.qpos)
        qpos[0] = float(qpos[0]) + 0.01
        _assign(_sim(vec).data.qpos, qpos)
        if hasattr(_sim(vec), "forward"):
            _sim(vec).forward()
        restore_state(vec, before)
        after = capture_state(vec)
    except Exception:
        return False
    return bool(np.allclose(before["qpos"], after["qpos"], atol=1e-5))


def _body_count(model) -> int:
    return int(model.nbody)


def _body_name(model, index: int) -> str:
    body = getattr(model, "body", None)
    if callable(body):
        try:
            return str(body(index).name)
        except Exception:
            pass
    names = getattr(model, "body_names", None)
    if names is not None and not callable(names):
        try:
            return str(names[index])
        except Exception:
            pass
    return f"body_{index}"


def _body_pos(data, index: int):
    import numpy as np

    xpos = getattr(data, "body_xpos", None)
    if xpos is None:
        xpos = data.xpos
    return np.asarray(xpos[index], dtype=float)


def _skip_body(name: str) -> bool:
    lowered = name.lower()
    return any(part in lowered for part in SKIP_BODY) or lowered in {"world", "body_0"}


def eef_from_obs(obs) -> Any:
    import numpy as np

    state = np.asarray(obs["observation.state"])
    if state.ndim == 2:
        state = state[0]
    return state[:3].astype(float)


def nearest_object(vec, obs) -> str:
    import numpy as np

    sim = _sim(vec)
    eef = eef_from_obs(obs)
    best_name = ""
    best_dist = None
    for index in range(_body_count(sim.model)):
        name = _body_name(sim.model, index)
        if _skip_body(name):
            continue
        dist = float(np.linalg.norm(_body_pos(sim.data, index) - eef))
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name or "unavailable"


def displace_nearest_object(vec, obs, offset) -> str:
    import numpy as np

    sim = _sim(vec)
    eef = eef_from_obs(obs)
    model = sim.model
    ranked = []
    for index in range(_body_count(model)):
        name = _body_name(model, index)
        if _skip_body(name):
            continue
        dist = float(np.linalg.norm(_body_pos(sim.data, index) - eef))
        ranked.append((dist, index, name))
    ranked.sort()
    if not ranked:
        raise RuntimeError("no scene body available to displace")
    njnt = int(model.njnt)
    for _dist, body_id, name in ranked:
        for joint in range(njnt):
            if int(model.jnt_bodyid[joint]) != body_id:
                continue
            if int(model.jnt_type[joint]) != 0:
                continue
            addr = int(model.jnt_qposadr[joint])
            qpos = np.array(sim.data.qpos, copy=True)
            qpos[addr : addr + 3] = qpos[addr : addr + 3] + np.asarray(offset, dtype=float)
            _assign(sim.data.qpos, qpos)
            if hasattr(sim, "forward"):
                sim.forward()
            _refresh_cached_obs(vec)
            return name
    raise RuntimeError("no free-joint object near the gripper to displace")


def apply_setback(stack: Stack, setback: dict[str, Any]):
    """Apply the frozen sim-side setback. Returns (obs, info, steps_added, succeeded)."""
    import numpy as np

    kind = setback["type"]
    params = setback.get("params") or {}
    if kind == "gripper_open":
        steps = int(params.get("open_steps", 10))
        gripper = float(params.get("gripper_action", GRIPPER_OPEN))
        action = np.zeros((1, 7), dtype=np.float32)
        action[0, -1] = gripper
        obs = current_obs(stack.vec)
        info = {"is_success": False}
        terminated = truncated = False
        taken = 0
        for _ in range(steps):
            obs, _reward, terminated, truncated, info = stack.vec.step(action)
            taken += 1
            if episode_done(terminated, truncated):
                break
        return obs, info, taken, success_flag(info)
    if kind == "object_displacement":
        obs = current_obs(stack.vec)
        name = displace_nearest_object(stack.vec, obs, params["offset"])
        print(f"Displaced {name} by {params['offset']}")
        return current_obs(stack.vec), {"is_success": False}, 0, False
    raise Stage0Stop("setback", f"unknown setback type {kind!r}")


@dataclass
class EpisodeLog:
    success: bool
    steps_to_success: int | None
    regrasp_count: int
    norms: list[float]
    frames: list[Any]
    nearest: str
    steps: int
    prefix_actions: list[Any] = field(default_factory=list)
    ended_during_prefix: bool = False


def _blank_steps(value: int | None) -> str | int:
    return "" if value is None else int(value)


def run_until(stack: Stack, obs, task: str, noise: NoiseSource, limit: int, frames: list[Any]):
    actions = []
    norms = []
    info = {"is_success": False}
    terminated = truncated = False
    success = False
    success_step = None
    taken = 0
    for _ in range(limit):
        obs, _reward, terminated, truncated, info, action = policy_step(stack, obs, task, noise)
        taken += 1
        actions.append(action)
        norms.append(action_norm(action))
        frames.append(frame_from_obs(obs))
        if success_flag(info) and not success:
            success = True
            success_step = taken
        if episode_done(terminated, truncated):
            break
    return obs, info, actions, norms, success, success_step, taken


def run_single(
    stack: Stack,
    *,
    task: str,
    seed: int,
    max_steps: int,
    video_path: Path | None = None,
    setback: dict[str, Any] | None = None,
    step_s: int | None = None,
    horizon_r: int | None = None,
) -> EpisodeLog:
    obs, _info = reset_env(stack, seed)
    frames = [frame_from_obs(obs)]
    noise = NoiseSource(seed, stack.chunk_size, stack.max_action_dim, stack.device)
    if setback is None:
        obs, info, _actions, norms, success, success_step, taken = run_until(
            stack, obs, task, noise, max_steps, frames
        )
        nearest = _safe_nearest(stack.vec, obs)
        if video_path is not None:
            write_mp4(video_path, frames)
        return EpisodeLog(success, success_step, 0, norms, frames, nearest, taken)

    if step_s is None or horizon_r is None:
        raise ValueError("setback episodes require S and R")
    obs, info, prefix_actions, prefix_norms, success, success_step, taken = run_until(
        stack, obs, task, noise, step_s, frames
    )
    ended_early = taken < step_s
    recovery_actions: list[Any] = []
    recovery_norms: list[float] = []
    if not ended_early and not success:
        obs, info, added, setback_success = apply_setback(stack, setback)
        frames.append(frame_from_obs(obs))
        taken += added
        if setback_success and success_step is None:
            success = True
            success_step = taken
        if not success_flag(info):
            reset_policy(stack)
            noise.reseed(post_noise_seed(seed))
            (
                obs,
                info,
                recovery_actions,
                recovery_norms,
                rec_success,
                rec_step,
                rec_taken,
            ) = run_until(stack, obs, task, noise, horizon_r, frames)
            if rec_success and success_step is None and rec_step is not None:
                success = True
                success_step = taken + rec_step
            taken += rec_taken
    nearest = _safe_nearest(stack.vec, obs)
    if video_path is not None:
        write_mp4(video_path, frames)
    return EpisodeLog(
        success=success,
        steps_to_success=success_step,
        regrasp_count=count_regrasps(recovery_actions),
        norms=prefix_norms + recovery_norms,
        frames=frames,
        nearest=nearest,
        steps=taken,
        prefix_actions=prefix_actions,
        ended_during_prefix=ended_early,
    )


def _safe_nearest(vec, obs) -> str:
    try:
        return nearest_object(vec, obs)
    except Exception as exc:
        return f"unavailable:{type(exc).__name__}"


def maybe_decide_snapshot(stack: Stack) -> None:
    if stack.snapshot_ok is not None:
        return
    stack.snapshot_ok = snapshot_branch_ok(stack.vec, True)
    if stack.snapshot_ok is False:
        print("Stage 1: snapshot probe failed after reset; each arm will replay the stored prefix")
    else:
        print("Stage 1: snapshot branch enabled")


def run_prefix(stack: Stack, task: str, seed: int, step_s: int):
    obs, _info = reset_env(stack, seed)
    maybe_decide_snapshot(stack)
    frames = [frame_from_obs(obs)]
    noise = NoiseSource(seed, stack.chunk_size, stack.max_action_dim, stack.device)
    obs, info, actions, norms, success, success_step, taken = run_until(
        stack, obs, task, noise, step_s, frames
    )
    snap = None
    snap_error = ""
    if taken >= step_s and not success:
        try:
            snap = capture_state(stack.vec)
        except Exception as exc:
            snap_error = f"{type(exc).__name__}: {exc}"
    return {
        "obs": obs,
        "info": info,
        "actions": actions,
        "norms": norms,
        "frames": frames,
        "success": success,
        "success_step": success_step,
        "taken": taken,
        "snap": snap,
        "snap_error": snap_error,
    }


def replay_prefix(stack: Stack, seed: int, actions: list[Any]):
    obs, _info = reset_env(stack, seed)
    frames = [frame_from_obs(obs)]
    info = {"is_success": False}
    for action in actions:
        obs, _reward, terminated, truncated, info = stack.vec.step(action)
        frames.append(frame_from_obs(obs))
        if episode_done(terminated, truncated):
            break
    return obs, info, frames


def run_recovery(
    stack: Stack,
    obs,
    task: str,
    seed: int,
    horizon_r: int,
    frames: list[Any],
):
    reset_policy(stack)
    noise = NoiseSource(post_noise_seed(seed), stack.chunk_size, stack.max_action_dim, stack.device)
    obs, info, actions, norms, success, success_step, taken = run_until(
        stack, obs, task, noise, horizon_r, frames
    )
    return obs, info, actions, norms, success, success_step, taken


def max_episode_steps(stack: Stack) -> int:
    try:
        return int(stack.vec.call("_max_episode_steps")[0])
    except Exception:
        return 280


def result_row(arm: str, seed: int, success: bool, steps: int | None, regrasps: int, tokens: int) -> dict[str, Any]:
    return {
        "arm": arm,
        "seed": int(seed),
        "success": int(bool(success)),
        "steps_to_success": _blank_steps(steps),
        "regrasp_count": int(regrasps),
        "tokens": int(tokens),
    }
