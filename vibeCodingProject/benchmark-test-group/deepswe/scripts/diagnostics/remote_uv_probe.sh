set -euo pipefail
PID=$(pgrep -x uv | head -n 1 || true)
if [ -z "$PID" ]; then
  echo UV_PROCESS_NOT_FOUND
  exit 0
fi
printf 'uv_pid=%s\n' "$PID"
printf 'uv_cmd='
tr '\0' ' ' < "/proc/${PID}/cmdline"
printf '\n'
du -sh "/proc/${PID}/root/root/.cache/uv" 2>/dev/null || true
du -sh "/proc/${PID}/root/root/.local/share/uv" 2>/dev/null || true
ss -tpn | grep "pid=${PID}" | head -n 8 || true
