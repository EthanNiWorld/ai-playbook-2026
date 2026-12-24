set -euo pipefail
cat > /etc/systemd/system/deepswe-image-cleanup.service <<'UNIT'
[Unit]
Description=DeepSWE finished-trial image cleanup

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /opt/deepswe/scripts/image_cleanup.py
Nice=10
UNIT
cat > /etc/systemd/system/deepswe-image-cleanup.timer <<'UNIT'
[Unit]
Description=Run DeepSWE finished-trial image cleanup every 5 minutes

[Timer]
OnBootSec=3min
OnUnitActiveSec=5min
AccuracySec=30s
Unit=deepswe-image-cleanup.service

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now deepswe-image-cleanup.timer
systemctl list-timers deepswe-image-cleanup.timer --no-pager || true
systemctl start deepswe-image-cleanup.service
systemctl is-active deepswe-image-cleanup.timer
df -h / | tail -n 1
