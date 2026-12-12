---
trigger: always_on
alwaysApply: true
---

# 本项目默认 Python 版本规则

## 核心约束

**本项目新建或重建 Python 虚拟环境时，默认使用 CPython 3.14 在发行渠道已提供二进制（bottled）的最新 patch（2026-12-12 为 3.14.11），且必须使用标准（GIL）构建。**

## 详细说明

1. **版本选择**：3.14 分支处于 bugfix / maintenance 阶段（首发 2025-10-07，EOL 2030-10），约每两个月发布一个维护版。默认取**发行渠道已提供二进制（bottled）的最新 3.14.x**，且不使用 `3.14.0` / `3.14.1` 这类首发版本。
   - Homebrew `python@3.14` formula 只提供最新 bottle，**无法 pin 到旧 patch**，因此"取次新 patch 等观察期"在本机渠道不可落地，实际口径是跟随渠道当前版本。
   - 2026-12-12 状态：Homebrew `python@3.14` 为 **3.14.11**（与 python.org 最新同版本，2026-12-08 发布），本机已升级到位。

2. **构建变体**：必须使用**标准（GIL）构建**。
   - free-threaded（`3.14t` / no-GIL）自 3.14 起已脱离实验状态，但**不支持 JIT**，且 PyTorch 对 3.14t 仅提供 experimental 支持，不得用于本项目的 GPU 推理、压测与采集脚本。
   - JIT 仍为实验特性，默认不启用。

3. **发行渠道**：本地使用 Homebrew `python@3.14` 或 uv managed 官方 CPython；远端 GPU 环境跟随官方镜像（vLLM 官方镜像已默认 `PYTHON_VERSION=3.14`），不在容器内另行指定解释器版本。

4. **与全局规则的关系**：全局规则 `~/.qoder/rules/python-venv-version.md` 中"禁止主动使用 3.14"一条**在本项目不适用**，本项目以 3.14 为默认（依据见背景章节）。全局规则的以下要求仍然有效：
   - 创建前必须先运行 `python3 --version` 确认当前版本；
   - 必须**显式指定解释器版本**，不得依赖裸 `python3`（本机 `/opt/homebrew/bin/python3` 链接已在 2026-12-12 升级中随旧 Cellar 清理移除，`python3` 现指向系统 `/usr/bin/python3`）。

5. **落版本方式**：
   ```
   python3.14 -m venv .venv      # 或 uv venv --python 3.14 --seed
   ```
   建完验证：`which python` 落在 `<dir>/.venv/bin/python`，`python -VV` 显示预期的 3.14.x。

6. **存量不迁移**：仅约束**新建与重建**的虚拟环境；仓库内现有 3.12 环境（如 `alibaba-ai-hub/ai-guardrails/.venv` 等）保持原样，不做回溯改造，与 `use-python-dotenv.md` 的存量处置口径一致。

7. **依赖验收要求**：3.14 上核心框架已可用（torch 有 cp314 wheel、vLLM 通过 `cp38-abi3` 兼容 3.14），但需源码编译的 CUDA 扩展（flash-attn、DeepGEMM、transformer-engine 等）在**任何** Python 版本都不发预编译 wheel，必须按依赖清单逐项验收；不得因"核心包能装上"判定完整 GPU 栈可用。

8. **重新评估触发条件**（任一出现才重开讨论）：
   - vLLM / SGLang 的 `requires-python` 下限抬到高于 3.14；
   - CPython 3.14 进入 security-only 且 3.15 生态成熟；
   - 依赖的 kernel 包（`sgl-*` / `flashinfer` / `deep-gemm`）停止发布 cp314 wheel。

## 背景与解决的问题

> **为什么需要这条规则**：2026-12-12 核查显示推理框架对 Python 的支持已分叉——vLLM main 的 `pyproject.toml` 写 `requires-python = ">=3.11,<3.15"`、classifiers 覆盖 3.11–3.14，官方 `docker/Dockerfile` 默认 `ARG PYTHON_VERSION=3.14`，stable 安装文档 Requirements 为 `Python: 3.11 – 3.14`，且 ROCm 10.1 与 Intel XPU 路径**只发 3.14 预编译 wheel**（其他版本会静默回落到 CUDA wheel 后报 `libcudart.so` 缺失）；SGLang main 官方镜像仍 pin `PYTHON_VERSION=3.12`、`requires-python = ">=3.11"`。同时全局规则 `python-venv-version.md` 写着"禁止主动使用 3.14"，与本项目实际所处的部署生态冲突，Agent 每次建环境都要临场判断，口径不一致。

> **解决什么问题**：为项目固定一条与官方部署栈一致的默认版本口径，消除"全局规则禁 3.14 / 官方镜像默认 3.14"的反复摇摆；同时显式排除 free-threaded 与 JIT 这两类不适合 GPU 推理的变体，避免误建 no-GIL 环境导致 PyTorch experimental 路径踩坑；并通过"存量不迁移 + 显式指定解释器 + 依赖逐项验收"三条约束，防止规则落地时产生批量环境重建或把"核心包能装上"误当成"完整 GPU 栈可用"。

> **为什么取最新 patch 而非次新**：维护版同样可能带回归（3.14.11 的 changelog 中修掉了一个 PyMutex 相关的性能回归），所以最初的判据是"发布满一个维护周期 + 渠道已提供二进制"、取 3.14.10。但 Homebrew formula 只提供最新 bottle、无法 pin 旧 patch，且 `brew info` 触发 autoupdate 后 stable 已推进到 3.14.11，该判据在本机渠道无法落地。最终裁决：跟随渠道当前 bottled 版本（3.14.11），不为等观察期而偏离渠道；若确需固定旧 patch，只能改用 `uv python install 3.14.10`（本机未装 uv）。
