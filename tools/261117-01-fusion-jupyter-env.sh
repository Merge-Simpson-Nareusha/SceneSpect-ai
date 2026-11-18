#!/usr/bin/env bash
# Prepare an isolated user-space GPU environment for the observed CUDA 12.2 host.
# This does not upload code/checkpoints, start the API, or open/configure ports.
# Usage from the uploaded project root: INSTALL_OK=1 bash tools/261117-01-fusion-jupyter-env.sh
set -Eeuo pipefail
umask 077

readonly UV_VERSION="0.13.8"
readonly VENV_DIR="${HOME:?HOME is not set}/.venvs/fusion-api-demo"
readonly UV_BIN_DIR="${HOME:?HOME is not set}/.local/bin"
readonly UV_PYTHON_DIR="${HOME:?HOME is not set}/.local/share/uv/python"

fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
need_file() { [[ -f "$1" ]] || fail "Project file missing: $1. Upload the project source separately first."; }

[[ "${INSTALL_OK:-0}" == "1" ]] || fail "Preflight only. After reviewing this script and satisfying all checks, run with INSTALL_OK=1."

# Refuse to install dependencies until all known platform and source blockers pass.
[[ -f requirements-fusion-api.txt ]] || fail "Run from the uploaded project root containing requirements-fusion-api.txt."
need_file fusion/api.py
need_file fusion/worker.py
need_file audio_events/yamnet.py
need_file Dockerfile
command -v python3 >/dev/null || fail "python3 is required to check the host driver version."
command -v nvidia-smi >/dev/null || fail "NVIDIA driver tools/GPU are unavailable in this JupyterHub session."
command -v curl >/dev/null || fail "curl is required to obtain the pinned uv installer."
command -v ffmpeg >/dev/null || fail "ffmpeg is missing. Ask the GPU server administrator to install the system ffmpeg package; this script does not install system packages."
command -v ffprobe >/dev/null || fail "ffprobe is missing. Ask the GPU server administrator to install the system ffmpeg package (it provides ffprobe); this script does not download a substitute."
[[ -w "$HOME" ]] || fail "User home is not writable."
[[ ! -e "$VENV_DIR" ]] || fail "Refusing to overwrite existing environment: $VENV_DIR"

DRIVER_VERSION="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n 1 | tr -d '[:space:]')"
[[ -n "$DRIVER_VERSION" ]] || fail "Could not read the NVIDIA driver version."
python3 - "$DRIVER_VERSION" <<'PY'
import sys

def parts(value):
    return tuple(int(piece) for piece in value.split(".")[:3])

version = parts(sys.argv[1])
minimum = parts("530.30.02")
if version < minimum:
    raise SystemExit(
        f"NVIDIA driver {sys.argv[1]} is below the CUDA 12.1 baseline 530.30.02."
    )
PY

mkdir -p "$(dirname "$VENV_DIR")" "$UV_BIN_DIR" "$UV_PYTHON_DIR"
if ! command -v uv >/dev/null; then
  installer="$(mktemp)"
  trap 'rm -f "$installer"' EXIT
  curl --fail --silent --show-error --location "https://astral.sh/uv/${UV_VERSION}/install.sh" --output "$installer"
  UV_INSTALL_DIR="$UV_BIN_DIR" UV_NO_MODIFY_PATH=1 sh "$installer"
  rm -f "$installer"
  trap - EXIT
fi
UV_BIN="$(command -v uv || true)"
if [[ -z "$UV_BIN" && -x "$UV_BIN_DIR/uv" ]]; then UV_BIN="$UV_BIN_DIR/uv"; fi
[[ -x "$UV_BIN" ]] || fail "uv installer completed, but uv was not found."

export UV_PYTHON_INSTALL_DIR="$UV_PYTHON_DIR"
"$UV_BIN" python install 3.10
"$UV_BIN" venv --python 3.10 "$VENV_DIR"
PY="$VENV_DIR/bin/python"

# Use the CUDA 12.1 PyTorch pair that fits the observed host driver.
"$UV_BIN" pip install --python "$PY" \
  --index-url https://download.pytorch.org/whl/cu121 \
  torch==2.5.1 torchvision==0.20.1

runtime_requirements="$(mktemp)"
trap 'rm -f "$runtime_requirements"' EXIT
sed \
  -e 's/^transformers==5\.20\.2$/transformers==4.57.2/' \
  -e 's/^tokenizers==0\.23\.3$/tokenizers==0.22.1/' \
  -e 's/^tensorflow==2\.21\.0$/tensorflow-cpu==2.21.0/' \
  requirements-fusion-api.txt > "$runtime_requirements"
"$UV_BIN" pip install --python "$PY" -r "$runtime_requirements"
rm -f "$runtime_requirements"
trap - EXIT

"$PY" - <<'PY'
import soundfile, tensorflow, tensorflow_hub, torch
from transformers import CLIPModel, CLIPProcessor

print("torch:", torch.__version__, "CUDA runtime:", torch.version.cuda)
print("tensorflow:", tensorflow.__version__, "soundfile:", soundfile.__version__)
assert CLIPModel and CLIPProcessor
if not torch.cuda.is_available():
    raise SystemExit("CUDA is not available in this JupyterHub session.")
print("CUDA smoke test:", torch.ones(1, device="cuda").item())
PY

printf 'Environment prepared at %s\n' "$VENV_DIR"
printf 'No API process was started and no network port was opened.\n'
