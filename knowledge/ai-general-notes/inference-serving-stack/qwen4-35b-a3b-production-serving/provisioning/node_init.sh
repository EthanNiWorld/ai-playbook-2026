#!/usr/bin/env bash
# Initialize a freshly provisioned GPU ECS node. Idempotent; every step reports PASS/FAIL
# and the script exits non-zero if any step failed. provision_gpu_nodes.py pushes and runs
# it through Cloud Assistant. Manual form on the node:
#   ERI_IP=<auxiliary ERI private IP> bash node_init.sh
set -uo pipefail

ERI_IP=${ERI_IP:-}
ERI_PREFIX=${ERI_PREFIX:-24}
DATA_DISK_GB=${DATA_DISK_GB:-500}
SYSTEM_DISK_GB=${SYSTEM_DISK_GB:-200}
MOUNT_POINT=${MOUNT_POINT:-/data}
DCGM_PORT=${DCGM_PORT:-9400}
DCGM_IMAGE=${DCGM_IMAGE:-nvcr.io/nvidia/k8s/dcgm-exporter:4.6.0-4.8.3-distroless}
# Bind to the private IP: peers in the VPC can scrape, the public address cannot.
DCGM_BIND=${DCGM_BIND:-$(hostname -I | awk '{print $1}')}
FAIL=0
export DEBIAN_FRONTEND=noninteractive

log() { echo "[node_init] $*"; }
pass() { log "PASS: $*"; }
fail() { log "FAIL: $*"; FAIL=1; }
# `cmd | grep -q` returns 141 under pipefail when grep exits first (SIGPIPE). Count matches
# instead; the pattern may be followed by a file name or read from stdin.
has() { grep -c "$@" >/dev/null 2>&1; }

# a. System disk: the driver image boots with a 100GB root; RunInstances resizes the disk
#    to 200GB and cloud-init grows the partition. Grow it here only if that did not happen.
ROOT_SRC=$(findmnt -no SOURCE /)
ROOT_KB=$(df -Pk / | awk 'NR==2{print $2}')
log "root filesystem $ROOT_SRC = $((ROOT_KB / 1024 / 1024))G (requested ${SYSTEM_DISK_GB}G)"
if [ "$ROOT_KB" -lt $((SYSTEM_DISK_GB * 9 / 10 * 1024 * 1024)) ]; then
  ROOT_PART=$(cat "/sys/class/block/$(basename "$ROOT_SRC")/partition" 2>/dev/null)
  ROOT_DISK=/dev/$(lsblk -ndo PKNAME "$ROOT_SRC" | head -1)
  command -v growpart >/dev/null || apt-get install -y -qq cloud-guest-utils
  growpart "$ROOT_DISK" "$ROOT_PART"
  if [ "$(findmnt -no FSTYPE /)" = "xfs" ]; then xfs_growfs / ; else resize2fs "$ROOT_SRC"; fi
  ROOT_KB=$(df -Pk / | awk 'NR==2{print $2}')
fi
if [ "$ROOT_KB" -ge $((SYSTEM_DISK_GB * 9 / 10 * 1024 * 1024)) ]; then
  pass "system disk $((ROOT_KB / 1024 / 1024))G"
else
  fail "system disk is $((ROOT_KB / 1024 / 1024))G, expected ${SYSTEM_DISK_GB}G"
fi

# Data disk holds models, containers and logs so the system disk never fills during pulls.
mkdir -p "$MOUNT_POINT"/{logs,models}
if ! mountpoint -q "$MOUNT_POINT"; then
  if [ "${DATA_DISK_KEEP:-0}" = "1" ]; then
    # A disk restored from a snapshot carries the model; formatting it would destroy it.
    fail "DATA_DISK_KEEP=1 and $MOUNT_POINT is not mounted; refusing to format any disk"
  else
  DEV=$(lsblk -ndo NAME,SIZE,TYPE,MOUNTPOINT | awk -v gb="$DATA_DISK_GB" \
    '$3=="disk" && $4=="" && $2 ~ ("^" gb "G") {print "/dev/"$1; exit}')
  if [ -n "${DEV:-}" ]; then
    if mkfs.ext4 -F "$DEV" >/dev/null 2>&1 && mount "$DEV" "$MOUNT_POINT"; then
      echo "$DEV $MOUNT_POINT ext4 defaults 0 0" >> /etc/fstab
      mkdir -p "$MOUNT_POINT"/{logs,models}
      pass "data disk $DEV mounted at $MOUNT_POINT"
    else
      fail "could not format/mount $DEV at $MOUNT_POINT"
    fi
  else
    log "no unmounted ${DATA_DISK_GB}G data disk found; using the system disk for $MOUNT_POINT"
  fi
  fi
else
  pass "$MOUNT_POINT already mounted ($(df -Ph "$MOUNT_POINT" | awk 'NR==2{print $2}'))"
fi

# b. eRDMA: the auxiliary ERI shows up as an extra NIC without an address. Configuring it
#    makes the device appear (erdma_0). Loading erdma/ib_uverbs alone proves nothing.
RDMA_STATE=absent
if [ -z "$ERI_IP" ]; then
  log "ERI_IP not set; skipping eRDMA configuration"
elif ip -o -4 addr show | has "inet $ERI_IP/"; then
  log "ERI address already configured on $(ip -o -4 addr show | awk -v ip="$ERI_IP" '$4 ~ ip {print $2}')"
else
  IFACE=$(ip -o link show | awk -F': ' '{print $2}' | sed 's/@.*//' \
    | grep -vE '^(lo|eth0|docker|veth|br-)' \
    | while read -r i; do ip -4 addr show dev "$i" 2>/dev/null | has inet || echo "$i"; done | head -1)
  if [ -z "${IFACE:-}" ]; then
    fail "no unconfigured NIC found for the ERI (attached and InUse?)"
  else
    ip addr replace "$ERI_IP/$ERI_PREFIX" dev "$IFACE"
    ip link set "$IFACE" mtu 1400
    ip link set "$IFACE" up
    log "configured $IFACE with $ERI_IP/$ERI_PREFIX mtu 1400 (not persistent across reboot)"
  fi
fi
if [ -n "$ERI_IP" ]; then
  for _ in $(seq 1 12); do
    if command -v rdma >/dev/null && rdma link show 2>/dev/null | has 'state ACTIVE'; then break; fi
    sleep 5
  done
  if command -v rdma >/dev/null; then rdma link show 2>&1 | head -5; fi
  if command -v ibv_devices >/dev/null; then ibv_devices 2>&1 | head -5; fi
  if rdma link show 2>/dev/null | has 'state ACTIVE' && [ -n "$(ibv_devices 2>/dev/null | tail -n +2)" ]; then
    RDMA_STATE=active; pass "eRDMA device ACTIVE"
  else
    fail "eRDMA device not ACTIVE; check ENI traffic mode and image eRDMA stack"
  fi
fi

# Mooncake registers GPU/DMA-BUF regions at startup even with MOONCAKE_RDMA_HOST_ONLY=1;
# without nvidia_peermem those registrations fail with ret=-202 / Operation not supported.
if modprobe nvidia_peermem 2>/dev/null && lsmod | has nvidia_peermem; then
  echo nvidia_peermem > /etc/modules-load.d/nvidia-peermem.conf
  pass "nvidia_peermem loaded"
elif [ "$RDMA_STATE" = "active" ]; then
  fail "nvidia_peermem did not load; Mooncake/NIXL MR registration will fail"
else
  log "nvidia_peermem not loaded (only needed with eRDMA)"
fi
# Raw RDMA bandwidth checks (ib_write_bw) need perftest; the image ships the eRDMA stack but not this.
if [ "$RDMA_STATE" = "active" ] && ! command -v ib_write_bw >/dev/null; then
  apt-get update -qq && apt-get install -y -qq perftest ibverbs-utils && pass "perftest installed" \
    || log "perftest install failed; ib_write_bw unavailable"
fi

# Optional: registry-1.docker.io timed out from cn-beijing. Mirrors are opt-in because they are
# third parties; apply before any image pull. Existing containers come back via their restart policy.
if [ -n "${DOCKER_REGISTRY_MIRRORS:-}" ]; then
  MIRROR_JSON=$(echo "$DOCKER_REGISTRY_MIRRORS" | sed 's/,/","/g; s/^/["/; s/$/"]/')
  if ! grep -qF "$DOCKER_REGISTRY_MIRRORS" /etc/docker/daemon.json 2>/dev/null; then
    mkdir -p /etc/docker
    printf '{"registry-mirrors":%s}\n' "$MIRROR_JSON" > /etc/docker/daemon.json
    systemctl restart docker
    log "docker registry mirrors configured (third-party; lab use only)"
  fi
fi

# e. DCGM exporter: AgentX reads PROF_PIPE_TENSOR_ACTIVE (Prefill compute) and
#    PROF_DRAM_ACTIVE (Decode bandwidth) to separate compute- from memory-bound phases.
#    The image's default field set carries no PROF_* metric, so a counters file is mounted.
#    Exactly three columns per line (field, type, help): a 5-column file makes 4.6.x exit with
#    "malformed CSV record; expected 3 fields".
COUNTERS=/etc/dcgm-exporter/counters.csv
mkdir -p /etc/dcgm-exporter
cat > "$COUNTERS" <<'CSV'
DCGM_FI_DEV_GPU_UTIL, gauge, GPU utilization (SM active time share).
DCGM_FI_DEV_FB_USED, gauge, Framebuffer memory used (MiB).
DCGM_FI_DEV_FB_FREE, gauge, Framebuffer memory free (MiB).
DCGM_FI_DEV_POWER_USAGE, gauge, Power draw (W).
DCGM_FI_DEV_POWER_MGMT_LIMIT, gauge, Power management limit (W).
DCGM_FI_DEV_SM_CLOCK, gauge, SM clock (MHz).
DCGM_FI_DEV_MEM_CLOCK, gauge, Memory clock (MHz).
DCGM_FI_DEV_GPU_TEMP, gauge, GPU temperature (C).
DCGM_FI_DEV_POWER_VIOLATION, counter, Throttling duration due to power constraints.
DCGM_FI_DEV_THERMAL_VIOLATION, counter, Throttling duration due to thermal constraints.
DCGM_FI_PROF_GR_ENGINE_ACTIVE, gauge, Ratio of time the graphics engine is active.
DCGM_FI_PROF_SM_ACTIVE, gauge, Ratio of SMs active.
DCGM_FI_PROF_SM_OCCUPANCY, gauge, Ratio of warps resident vs. maximum.
DCGM_FI_PROF_PIPE_TENSOR_ACTIVE, gauge, Ratio of cycles the tensor pipe is active.
DCGM_FI_PROF_PIPE_FP32_ACTIVE, gauge, Ratio of cycles the FP32 pipe is active.
DCGM_FI_PROF_PIPE_FP16_ACTIVE, gauge, Ratio of cycles the FP16 pipe is active.
DCGM_FI_PROF_DRAM_ACTIVE, gauge, Ratio of DRAM cycles active (bandwidth).
CSV
dcgm_prof_ready() {
  curl -s --max-time 5 "http://$DCGM_BIND:$DCGM_PORT/metrics" 2>/dev/null | has '^DCGM_FI_PROF_DRAM_ACTIVE'
}
if ! command -v docker >/dev/null; then
  fail "docker not found; cannot start dcgm-exporter container"
elif dcgm_prof_ready; then
  log "dcgm-exporter already serving PROF metrics"
else
  # A container stuck in a restart loop (bad counters file) must be replaced, not trusted.
  docker rm -f dcgm-exporter >/dev/null 2>&1
  docker pull "$DCGM_IMAGE" && docker run -d --name dcgm-exporter --restart unless-stopped \
    --gpus all --cap-add SYS_ADMIN -p "$DCGM_BIND:$DCGM_PORT:9400" \
    -v "$COUNTERS:/etc/dcgm-exporter/default-counters.csv:ro" "$DCGM_IMAGE" >/dev/null \
    || fail "dcgm-exporter container failed to start (image pull or nvidia runtime); see docker logs dcgm-exporter"
fi
DCGM_OK=0
METRICS_FILE=/tmp/dcgm_metrics.txt
# PROF_* can appear a few samples after the DEV_* metrics; wait for them, not for any output.
for _ in $(seq 1 12); do
  curl -s --max-time 5 "http://$DCGM_BIND:$DCGM_PORT/metrics" -o "$METRICS_FILE" 2>/dev/null
  has '^DCGM_FI_PROF_DRAM_ACTIVE' "$METRICS_FILE" && break
  sleep 5
done
if has '^DCGM_FI_DEV_GPU_UTIL' "$METRICS_FILE"; then
  TENSOR=$(grep -c '^DCGM_FI_PROF_PIPE_TENSOR_ACTIVE' "$METRICS_FILE")
  DRAM=$(grep -c '^DCGM_FI_PROF_DRAM_ACTIVE' "$METRICS_FILE")
  if [ "$TENSOR" -gt 0 ] && [ "$DRAM" -gt 0 ]; then
    DCGM_OK=1; pass "dcgm-exporter at http://$DCGM_BIND:$DCGM_PORT/metrics with PROF metrics"
  else
    fail "dcgm-exporter is up but PROF_* metrics are missing (tensor=$TENSOR dram=$DRAM); another profiler or host DCGM may hold the profiling interface"
  fi
else
  fail "dcgm-exporter not reachable at http://$DCGM_BIND:$DCGM_PORT/metrics; see docker logs dcgm-exporter"
fi

nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv,noheader 2>&1 | head -4
log "SUMMARY disk=$((ROOT_KB / 1024 / 1024))G rdma=$RDMA_STATE dcgm_prof=$DCGM_OK"
exit $FAIL
