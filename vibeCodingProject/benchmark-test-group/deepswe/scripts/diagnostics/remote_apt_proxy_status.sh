set -euo pipefail
systemctl show deepswe-apt-proxy.service -p ActiveState -p SubState -p ExecMainStatus -p NRestarts
ss -ltnp | grep ':18081' || true
journalctl -u deepswe-apt-proxy.service -n 20 --no-pager
