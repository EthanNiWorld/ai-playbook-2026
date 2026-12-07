#!/usr/bin/env bash
# Build the tested vLLM Mooncake image from the official Qwen4 image.
set -euo pipefail
BASE_IMAGE=${BASE_IMAGE:-vllm/vllm-openai:qwen4}
IMAGE=${IMAGE:-vllm/vllm-openai:qwen4-mooncake}
VERSION=${VERSION:-0.3.14}
BUILD_NAME=qwen4-mooncake-build

# docker commit preserves the command used in the build container. The serving
# script therefore passes --entrypoint vllm explicitly instead of relying on it.
docker rm -f "$BUILD_NAME" >/dev/null 2>&1 || true
docker run --name "$BUILD_NAME" --entrypoint /bin/sh \
  "$BASE_IMAGE" -c \
  "uv pip install --system 'mooncake-transfer-engine-cuda13==$VERSION'"
docker commit "$BUILD_NAME" "$IMAGE"
docker rm "$BUILD_NAME"
docker image inspect "$IMAGE" --format '{{.Id}}'
