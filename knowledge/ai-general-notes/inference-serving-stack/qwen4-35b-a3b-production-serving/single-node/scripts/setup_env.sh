#!/usr/bin/env bash
# Qwen4-35B-A3B bench environment setup on a fresh GPU ECS (Ubuntu 22.04 GPU image).
# Idempotent. Run: nohup bash setup_env.sh > /root/setup_env.log 2>&1 &
set -uo pipefail

mkdir -p /data/logs /data/models

# 1. mount the 500 GiB data disk at /data
if ! mountpoint -q /data; then
  DEV=$(lsblk -ndo NAME,SIZE,TYPE,MOUNTPOINT | awk '$3=="disk" && $4=="" && $2 ~ /500G/ {print "/dev/"$1; exit}')
  if [ -n "${DEV:-}" ]; then
    mkfs.ext4 -F "$DEV" && mount "$DEV" /data && echo "$DEV /data ext4 defaults 0 0" >> /etc/fstab
    echo "mounted $DEV at /data"
  else
    echo "no unmounted 500G disk found, using system disk"
  fi
fi
mkdir -p /data/logs /data/models

# 2. modelscope client
python3 -m pip --version || (apt-get update && apt-get install -y python3-pip python3-venv)
python3 -m pip install -q -i https://mirrors.aliyun.com/pypi/simple/ --upgrade modelscope \
  || python3 -m pip install -q --break-system-packages -i https://mirrors.aliyun.com/pypi/simple/ --upgrade modelscope

# 3. download FP8 weights
if [ ! -f /data/models/Qwen4-35B-A3B-FP8/config.json ]; then
  modelscope download --model Qwen/Qwen4-35B-A3B-FP8 --local_dir /data/models/Qwen4-35B-A3B-FP8
fi

du -sh /data/models/Qwen4-35B-A3B-FP8
ls /data/models/Qwen4-35B-A3B-FP8/config.json
