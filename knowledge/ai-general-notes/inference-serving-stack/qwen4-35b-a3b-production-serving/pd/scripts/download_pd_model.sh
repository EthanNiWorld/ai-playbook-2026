#!/usr/bin/env bash
# Download/resume only the model weights; does not mutate the matched PD runtime.
set -euo pipefail
MODEL_DIR=${MODEL_DIR:-/data/models/Qwen4-35B-A3B-FP8}
mkdir -p "$MODEL_DIR"
HF_XET_HIGH_PERFORMANCE=1 python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(repo_id="Qwen/Qwen4-35B-A3B-FP8",
                  local_dir="/data/models/Qwen4-35B-A3B-FP8", max_workers=16)
PY
touch "$MODEL_DIR/.download_complete"
ls "$MODEL_DIR/config.json"
du -sh "$MODEL_DIR"
