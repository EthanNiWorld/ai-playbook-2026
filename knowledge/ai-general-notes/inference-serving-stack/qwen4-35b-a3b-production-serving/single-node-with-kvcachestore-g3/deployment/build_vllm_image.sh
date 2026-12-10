#!/usr/bin/env bash
# Build the vLLM image with the kvcs SDK (see Dockerfile.vllm-kvcs), then check
# that the tiering module and the SDK spec import in it.
# Usage: bash build_vllm_image.sh
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

IMAGE_BASE=${IMAGE_BASE:-vllm/vllm-openai:qwen4}
KVCS_SDK_VERSION=${KVCS_SDK_VERSION:-0.8.0}     # keep equal to KVCS_VERSION in install_g3.sh

# Pull the base first: a build must not start a second pull of the same image.
docker pull "$IMAGE_BASE"
docker build \
  --build-arg BASE="$IMAGE_BASE" \
  --build-arg KVCS_SDK_VERSION="$KVCS_SDK_VERSION" \
  -f "$SCRIPT_DIR/Dockerfile.vllm-kvcs" -t "$IMAGE" "$SCRIPT_DIR"

mkdir -p "$BENCH_ROOT"
{
  echo "base: $IMAGE_BASE"
  docker inspect --format 'base digest: {{index .RepoDigests 0}}' "$IMAGE_BASE"
  docker inspect --format "derived id: {{.Id}}" "$IMAGE"
  # The guide asks for vLLM >= 0.23.0 and SDK >= 0.8.0; a base image without the
  # tiering module fails this import and ends the script.
  docker run --rm --entrypoint python3 "$IMAGE" -c "import vllm; from vllm.v1.kv_offload.tiering.spec import TieringOffloadingSpec; from kvcs.integrations.vllm.tiering import KvcsTieringSpec; print('vllm', vllm.__version__, 'tiering module OK')"
} | tee "$BENCH_ROOT/image.txt"

# Names of the dataset flags of the bench client differ across vLLM versions.
# Without these lines workload W2 needs other flag names in run_kvcs_bench.sh.
echo "bench client dataset flags:"
docker run --rm --entrypoint vllm "$IMAGE" bench serve --help=all 2>/dev/null \
  | grep -E "^  --(dataset-name|prefix-repetition-num-prefixes|prefix-repetition-prefix-len|prefix-repetition-suffix-len|prefix-repetition-output-len)" | cut -c1-120 \
  || echo "no prefix repetition flags found; workload W2 needs other flag names in run_kvcs_bench.sh"
