set -euo pipefail
cat > /etc/systemd/system/deepswe-apt-proxy.service <<'EOF'
[Unit]
Description=DeepSWE HTTP-only apt mirror proxy
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/deepswe/scripts/apt_proxy.py
Restart=on-failure
RestartSec=2
User=root
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now deepswe-apt-proxy.service
systemctl is-active deepswe-apt-proxy.service
python3 - <<'PY'
import socket
connection = socket.create_connection(("172.17.0.1", 18081), timeout=3)
connection.close()
print("APT_PROXY_LISTENING")
PY
