#!/usr/bin/env bash
# Round 2 probe: confirm which UCX transport is actually selected, and measure cross-node bandwidth.
# Env: ROLE=prefill|decode ; PEER_IP=<decode node private ip, prefill only>
# Run inside the instance (e.g. via Cloud Assistant RunCommand).
echo "===== ROLE: ${ROLE:-unknown} ====="
hostname; date -u +%FT%TZ

echo "===== RDMA (full) ====="
echo "-- /sys/class/infiniband:"; ls -A /sys/class/infiniband 2>&1
echo "-- /dev/infiniband:"; ls -A /dev/infiniband 2>&1
echo "-- ibv_devices:"; (command -v ibv_devices >/dev/null && ibv_devices) 2>&1
echo "-- rdma link:"; (command -v rdma >/dev/null && rdma link) 2>&1
echo "-- erdma in dmesg:"; (dmesg 2>/dev/null | grep -i erdma | head -5) || echo "none"
echo "-- NICs:"; ip -br link 2>&1 | head
echo "-- link speed (Mb/s):"
for i in $(ls /sys/class/net); do
  [ "$i" = lo ] && continue
  printf '   %s: ' "$i"; cat "/sys/class/net/$i/speed" 2>/dev/null || echo "n/a"
done

echo "===== UCX ARTIFACTS ====="
find /data/qwen4-env -maxdepth 8 -name "ucx_info" 2>/dev/null | head -3
find /data/qwen4-env -maxdepth 8 -name "libucp.so*" 2>/dev/null | head -3

echo "===== UCX TRANSPORT SELECTION ====="
UCX_LOG_LEVEL=info /data/qwen4-env/bin/python - >/tmp/ucx_probe.log 2>&1 <<'PY'
from nixl._api import nixl_agent
a = nixl_agent("probe2")
print("NIXL plugins:", a.get_plugin_list())
PY
echo "ucx log lines: $(wc -l < /tmp/ucx_probe.log)"
grep -iE "transport|ucp_|rc_|tcp|ib_|cuda|available|selected|device" /tmp/ucx_probe.log | head -40
echo "-- tail:"; tail -5 /tmp/ucx_probe.log

echo "===== IPERF3 ====="
if ! command -v iperf3 >/dev/null; then
  (apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y iperf3) >/tmp/iperf_install.log 2>&1 || echo "iperf3 install failed"
fi
command -v iperf3 || echo "no iperf3 available"

if [ "${ROLE:-}" = decode ]; then
  echo "starting iperf3 server on 5201 for up to 240s"
  timeout 240 iperf3 -s -p 5201
elif [ "${ROLE:-}" = prefill ]; then
  echo "waiting for peer iperf3 port 5201 ..."
  up=0
  for _ in $(seq 1 60); do
    if timeout 2 bash -c "cat < /dev/null > /dev/tcp/${PEER_IP}/5201" 2>/dev/null; then up=1; break; fi
    sleep 3
  done
  echo "peer reachable: $up"
  if [ "$up" = 1 ]; then
    echo "-- single stream:"; iperf3 -c "$PEER_IP" -p 5201 -t 10
    echo "-- 4 parallel streams:"; iperf3 -c "$PEER_IP" -p 5201 -t 10 -P 4
  fi
fi
echo "===== DONE ====="
