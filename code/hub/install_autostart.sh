#!/bin/bash
# Raspberry Pi / Linux: starts the MineLoop hub at every boot (systemd).
# Windows: use start_hub.bat; see code/hub/README.md.
# Build first (cargo build --release -p mineloop-hub in code/), put the settings in
# /etc/mineloop/control.env, then run once from code/hub:   bash install_autostart.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
CODE="$(dirname "$DIR")"
BIN="$CODE/target/release/mineloop-hub"
[ -x "$BIN" ] || { echo "Build first: cd $CODE && cargo build --release -p mineloop-hub"; exit 1; }
[ -f /etc/mineloop/control.env ] || { echo "Create /etc/mineloop/control.env first (see README)."; exit 1; }
USER_NAME="$(whoami)"
sudo tee /etc/systemd/system/mineloop.service > /dev/null <<UNIT
[Unit]
Description=MineLoop hub
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
SupplementaryGroups=dialout
WorkingDirectory=$DIR
Environment=MINELOOP_CODE_DIR=$CODE
EnvironmentFile=/etc/mineloop/control.env
ExecStart=$BIN
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now mineloop.service
echo "Done. Check it with:  systemctl status mineloop"
echo "Stop it with:         sudo systemctl stop mineloop"
