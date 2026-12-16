#!/usr/bin/env bash
# Install the MineLoop hub agent as a systemd service on a Linux hub laptop.
# Windows: use start_agent.bat instead.
# Run from anywhere inside the repository checkout:  bash crm/iot/install_agent.sh
# It does not enable live SMS; that stays a manual hub.env change (AGENTS.md).
set -euo pipefail

IOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$IOT_DIR/../.." && pwd)"
RUN_USER="${SUDO_USER:-$USER}"

if [[ ! -f "$IOT_DIR/config/hub.env" ]]; then
  cp "$IOT_DIR/config/hub.env.example" "$IOT_DIR/config/hub.env"
  chmod 600 "$IOT_DIR/config/hub.env"
  echo "Created crm/iot/config/hub.env from the template. Edit it (CRM URL, key, site and hub id),"
  echo "then run this script again."
  exit 1
fi
if [[ ! -f "$IOT_DIR/config/site_devices.json" ]]; then
  cp "$IOT_DIR/config/site_devices.example.json" "$IOT_DIR/config/site_devices.json"
  echo "Created crm/iot/config/site_devices.json from the example; check it matches this bench."
fi
chmod 600 "$IOT_DIR/config/hub.env"
mkdir -p "$IOT_DIR/data"

echo "Checking the setup..."
( cd "$IOT_DIR" && python3 -m hub_agent doctor ) || {
  echo "doctor found a FAIL above. Fix it and run this script again."; exit 1; }

sed -e "s|__USER__|$RUN_USER|g" -e "s|__REPO__|$REPO|g" \
  "$IOT_DIR/config/mineloop-hub-agent.service" | sudo tee /etc/systemd/system/mineloop-hub-agent.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now mineloop-hub-agent
echo "Installed. Follow it with:  journalctl -u mineloop-hub-agent -f"
