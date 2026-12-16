#!/bin/bash
# Linux laptop only: makes the MineLoop hub start by itself at every boot.
# (Windows: use start_hub.bat; see code/bench/README.md.)
# Run once, from the folder that holds mineloop_hub.py:   bash install_autostart.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="$(whoami)"
sudo tee /etc/systemd/system/mineloop.service > /dev/null <<EOF
[Unit]
Description=MineLoop hub (Station 2 grading dashboard)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$DIR
EnvironmentFile=/etc/mineloop/control.env
ExecStart=/usr/bin/python3 $DIR/mineloop_hub.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now mineloop.service
echo "Done. Check it with:  systemctl status mineloop"
echo "Stop it with:         sudo systemctl stop mineloop"
