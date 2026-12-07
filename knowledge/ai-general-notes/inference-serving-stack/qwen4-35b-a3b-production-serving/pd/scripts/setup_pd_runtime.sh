#!/usr/bin/env bash
# Install the PD runtime independently of the model download. INSTALL_AGENTX=1 on the client/proxy node.
set -euo pipefail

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
if [ "${INSTALL_AGENTX:-0}" = 1 ]; then
  /data/qwen4-env/bin/pip install -U agentx-harness==1.0.14
fi
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y nvidia-driver-590-open
/data/qwen4-env/bin/python -c 'import vllm, nixl; print(vllm.__version__)'
