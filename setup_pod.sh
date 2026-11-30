#!/usr/bin/env bash
# Idempotent setup for a RunPod official PyTorch CUDA image.
# Safe to re-run. Does not install Meta-World.
# Do not print /etc/rp_environment; it can contain secrets.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ -f /etc/rp_environment ]]; then
  set -a
  # shellcheck disable=SC1091
  source /etc/rp_environment
  set +a
fi

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "ERROR: python3 was not found on PATH" >&2
  exit 1
fi

if ! "$PY" - <<'PY'
import sys
print(f"python {sys.version.split()[0]}")
if sys.version_info < (3, 12):
    sys.stderr.write(
        f"Python {sys.version.split()[0]} is older than 3.12. "
        "LeRobot 0.7.0 requires Python >= 3.12.\n"
    )
    raise SystemExit(1)
PY
then
  echo "ERROR: Python is older than 3.12. LeRobot 0.7.0 requires Python >= 3.12." >&2
  exit 1
fi

ENV_FILE="$ROOT/env.sh"
cat >"$ENV_FILE" <<'EOF'
# Headless MuJoCo / PyOpenGL. Source this before stage0 or the pilot.
export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl
EOF
# shellcheck disable=SC1090
source "$ENV_FILE"

if command -v apt-get >/dev/null 2>&1; then
  need=()
  for pkg in libegl1 libgl1 libglib2.0-0 libgles2 ffmpeg; do
    if ! dpkg -s "$pkg" >/dev/null 2>&1; then
      need+=("$pkg")
    fi
  done
  if [[ ${#need[@]} -gt 0 ]]; then
    echo "Installing missing packages: ${need[*]}"
    if [[ "$(id -u)" -eq 0 ]]; then
      apt-get update
      apt-get install -y --no-install-recommends "${need[@]}"
    elif command -v sudo >/dev/null 2>&1; then
      sudo apt-get update
      sudo apt-get install -y --no-install-recommends "${need[@]}"
    else
      echo "ERROR: missing ${need[*]} and neither root nor sudo is available" >&2
      exit 1
    fi
  else
    echo "EGL/ffmpeg packages already present"
  fi
else
  echo "apt-get not found; assuming libegl, libgles, and ffmpeg are already installed"
fi

install_with() {
  local python="$1"
  shift
  "$python" -m pip install --upgrade-strategy only-if-needed \
    "lerobot[smolvla,libero]==0.7.0" \
    statsmodels scipy pandas matplotlib imageio imageio-ffmpeg marimo \
    "$@"
}

if ! install_with "$PY"; then
  echo "System pip install failed; creating $ROOT/.venv and retrying"
  "$PY" -m venv "$ROOT/.venv"
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
  PY="$ROOT/.venv/bin/python"
  install_with "$PY"
  cat >>"$ENV_FILE" <<EOF
# Project venv created because system pip refused the install.
source "$ROOT/.venv/bin/activate"
EOF
fi

if ! "$PY" -c "import lerobot"; then
  echo "ERROR: lerobot did not import after install" >&2
  exit 1
fi

# Pre-create LIBERO's default config so importing libero is non-interactive.
# libero/libero/__init__.py prompts for a custom dataset path when ~/.libero/config.yaml is missing.
"$PY" - <<'LIBEROCFG'
import importlib.util
import os
from pathlib import Path

import yaml

cfg_dir = Path(os.environ.get("LIBERO_CONFIG_PATH", Path.home() / ".libero"))
cfg_dir.mkdir(parents=True, exist_ok=True)
cfg = cfg_dir / "config.yaml"
if not cfg.exists():
    spec = importlib.util.find_spec("libero.libero")
    if spec is None or not spec.origin:
        raise SystemExit("ERROR: libero.libero was not found after install")
    root = Path(spec.origin).resolve().parent
    data = {
        "benchmark_root": str(root),
        "bddl_files": str(root / "bddl_files"),
        "init_states": str(root / "init_files"),
        "datasets": str(root.parent / "datasets"),
        "assets": str(root / "assets"),
    }
    cfg.write_text(yaml.safe_dump(data))
    print(f"Wrote default LIBERO config {cfg}")
else:
    print(f"LIBERO config already present: {cfg}")
LIBEROCFG

"$PY" - <<'PY'
import importlib.metadata as md
import lerobot
import torch

def ver(*names):
    for name in names:
        try:
            return md.version(name)
        except md.PackageNotFoundError:
            continue
    return "not-installed"

cuda = torch.version.cuda
gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "no CUDA device"
print(f"python {__import__('sys').version.split()[0]}")
print(f"torch {torch.__version__}")
print(f"cuda {cuda}")
print(f"lerobot {ver('lerobot')}")
print(f"hf-libero {ver('hf-libero', 'libero')}")
print(f"mujoco {ver('mujoco')}")
print(f"gpu {gpu}")
print(f"lerobot_import {lerobot.__file__}")
PY

echo "Wrote $ENV_FILE"
echo "If you ran this with bash, run: source env.sh"
