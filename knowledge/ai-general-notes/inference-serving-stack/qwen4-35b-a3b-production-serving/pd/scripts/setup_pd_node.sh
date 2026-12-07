#!/usr/bin/env bash
# Prepare a Qwen4 PD lab node. Run with nohup; safe to leave the driver reboot for the orchestrator.
set -uo pipefail

mkdir -p /data/logs /data/models
if ! mountpoint -q /data; then
  DEV=$(lsblk -ndo NAME,SIZE,TYPE,MOUNTPOINT | awk '$3=="disk" && $4=="" && $2 ~ /500G/ {print "/dev/"$1; exit}')
  if [ -n "${DEV:-}" ]; then
    mkfs.ext4 -F "$DEV" && mount "$DEV" /data && echo "$DEV /data ext4 defaults 0 0" >> /etc/fstab
  fi
fi
mkdir -p /data/logs /data/models

python3 -m pip --version || (apt-get update && apt-get install -y python3-pip)
python3 -m pip install -q --upgrade modelscope huggingface_hub hf_transfer || python3 -m pip install -q --break-system-packages --upgrade modelscope huggingface_hub hf_transfer
if [ ! -f /data/models/Qwen4-35B-A3B-FP8/.download_complete ]; then
  HF_XET_HIGH_PERFORMANCE=1 python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(repo_id="Qwen/Qwen4-35B-A3B-FP8",
                  local_dir="/data/models/Qwen4-35B-A3B-FP8", max_workers=16)
PY
  touch /data/models/Qwen4-35B-A3B-FP8/.download_complete
fi

if [ ! -x /data/miniconda/bin/python ]; then
  curl -fsSL https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -o /tmp/miniconda.sh || \
    curl -fsSL https://mirrors.tuna.tsinghua.edu.cn/anaconda/miniconda/Miniconda3-latest-Linux-x86_64.sh -o /tmp/miniconda.sh
  bash /tmp/miniconda.sh -b -p /data/miniconda >/dev/null
fi
if [ ! -x /data/qwen4-env/bin/python ]; then
  /data/miniconda/bin/conda create -y -p /data/qwen4-env python=3.12 -c https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main --override-channels >/root/pd_conda.log 2>&1
fi
/data/qwen4-env/bin/pip install -U vllm --pre --extra-index-url https://wheels.vllm.ai/nightly
/data/qwen4-env/bin/pip install -U nixl

apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y nvidia-driver-590-open

/data/qwen4-env/bin/python -c 'import vllm; print(vllm.__version__)'
ls /data/models/Qwen4-35B-A3B-FP8/config.json
