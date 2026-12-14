# MineLoop IoT Code — Edge Hub, Backup Controllers & Communications

[← Root README](../README.md) · [System Design](../docs/SYSTEM-DESIGN.md) · [CRM Design](../crm/README.md) · [Final Reports](../report/README.md) · [Research & Proofs](../research/README.md)

---

## Purpose

This directory contains the embedded software, edge-control services, and hardware communication utilities powering **MineLoop** across remote M-sand quarry sites.

---

## IoT Control Architecture

MineLoop uses a **dual-tier edge control architecture** built for dusty, connectivity-constrained quarry environments:

| Tier | Platform | Responsibilities |
| :--- | :--- | :--- |
| **Main Edge Hub** | **Raspberry Pi** | Process orchestration, local live dashboard hosting, persistent telemetry logging, synchronization with the [Custom MineLoop CRM](../crm/README.md), and cellular **GSM SMS** alerts & buyer updates. |
| **Backup & Distributed IoT Nodes** | **ESP32** | Redundant failover supervision alongside distributed field sensing and actuation—covering screened intake level shutoff, continuous load-cell dewatering tracking, flowless weight-based water volume accounting, inline optical turbidity grading, fail-safe-to-Grade-C diverter control, and hardware E-stop monitoring. |

---

## Bench Prototype

The bench prototype uses boards already in hand instead of ESP32 nodes ([D-12](../docs/DECISIONS.md)): a **Raspberry Pi 3 hub**, a **NodeMCU** pit node, an **Arduino Mega** for Station 1 (dewatering) and an **Arduino Uno** for Station 2 (grading), plus the Neoway M590E modem. Wiring, power and safety behaviour are in [`BENCH-WIRING.md`](BENCH-WIRING.md) (draft).

---

## Current & Planned Directory Layout

| Path | Status | Description |
| :--- | :--- | :--- |
| [`BENCH-WIRING.md`](BENCH-WIRING.md) | **Draft** | Bench prototype wiring, power and safety behaviour. |
| [`bench/`](bench/README.md) | **Partial** | Bench programs: Pi hub step 1, Uno Station 2 (manual grading), laptop dashboard. Mega Station 1 and NodeMCU pit node planned. |
| [`send_sms.py`](send_sms.py) | **Available** | Standalone Python CLI utility for sending offline GSM-03.38 SMS alerts and buyer notifications via a Neoway M590 serial cellular modem. |
| `raspberry_pi/` | *(Planned)* | Main edge hub orchestrator, local operator dashboard, telemetry store, and CRM sync client. |
| `esp32/` | *(Planned)* | Failover controller firmware and distributed IoT station firmware modules. |
| `shared/` | *(Planned)* | Common telemetry payload schemas, alert event definitions, and serial/network protocol specs. |

---

## GSM SMS Utility (`send_sms.py`)

[`send_sms.py`](send_sms.py) interfaces directly with a **Neoway M590** GSM modem over a serial connection (`8-N-1`) using standard AT commands. It enables connectivity-independent quarry operator alerts (sensor faults, fail-safe trips, batch dewatering ready) and buyer dispatch updates from the Raspberry Pi host.

### What It Does
1. Opens the serial port and verifies basic modem responsiveness (`AT`).
2. Runs pre-flight diagnostics (`ATI`, `AT+CPIN?`, `AT+CSQ`, `AT+CREG?`, `AT+COPS?`, `AT+CSCA?`, `AT+CMGF?`, `AT+CSCS?`, `AT+CSMP?`, `AT+CSMS?`) and aborts cleanly if the SIM is not `READY`, the modem is unregistered, or mobile-originated SMS service is unavailable.
3. Validates the recipient number (7–15 digits, optional leading `+`) and encodes the text strictly using the **GSM 03.38** single-part alphabet (up to 160 septets).
4. Sets text mode (`AT+CMGF=1`) and GSM charset (`AT+CSCS="GSM"`), submits the SMS via `AT+CMGS` terminated with `Ctrl+Z` (`0x1A`), and confirms modem acceptance (`+CMGS` followed by `OK`).

### Prerequisites
- Python 3
- [`pyserial`](https://pypi.org/project/pyserial/) (`pip install pyserial`)
- Neoway M590 GSM modem connected via USB-to-serial adapter (or Raspberry Pi UART) with an active SMS-capable SIM card

### Configuration (`.env` → Future CRM Config)
Copy [`../.env.example`](../.env.example) to `.env` in the repository root and set your local values (`.env` is gitignored):

```dotenv
MINELOOP_SMS_TO=+91XXXXXXXXXX
MINELOOP_SMS_PORT=COM12
MINELOOP_SMS_BAUD=9600
```

`send_sms.py` loads `.env` automatically without extra dependencies (explicit CLI flags and OS environment variables override `.env`). In a future release, operator and buyer SMS recipient routing will move from `.env` into centralized **Custom MineLoop CRM configuration** ([`crm/README.md`](../crm/README.md)).

### CLI Arguments

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--port` | `MINELOOP_SMS_PORT` or `COM12` | Serial device path (e.g., `COM12` on Windows; `/dev/ttyUSB0` or `/dev/serial0` on Raspberry Pi/Linux). |
| `--baud` | `MINELOOP_SMS_BAUD` or `9600` | Serial baud rate (`8-N-1`). |
| `--to` | `MINELOOP_SMS_TO` from `.env` | Recipient phone number: 7–15 digits with optional leading `+` (e.g., `+91XXXXXXXXXX`). Required via flag or `.env`. |
| `--message` | Test SMS text | Plain-text GSM 03.38 message (maximum 160 septets). |
| `--timeout` | `60` | Seconds to wait for final `+CMGS` / `OK` confirmation after submission. |

### Usage Examples

**Raspberry Pi / Linux:**
```bash
python3 send_sms.py \
  --port /dev/ttyUSB0 \
  --baud 9600 \
  --to "+91XXXXXXXXXX" \
  --message "MineLoop alert: Batch dewatering complete and ready for pressing."
```

**Windows (PowerShell):**
```powershell
python send_sms.py --port COM12 --baud 9600 --to "+91XXXXXXXXXX" --message "MineLoop alert: Fail-safe triggered - routing locked to Grade C."
```

---

## Engineering & Safety Conventions

- **Fail-Safe Defaults:** Any optical sensor fault, disconnected line, frozen reading, timeout, or emergency stop must default water routing to **Grade C** recirculation, cut sludge feed pumping, and require manual operator restart.
- **No Secrets or Personal Numbers in Code:** Keep phone numbers, SIM PINs, Wi-Fi credentials, and CRM API tokens in environment variables or untracked local config files—never hardcode production credentials in tracked source files.
- **Calibration Traceability:** Link any sensor calibration curves or field validation logs to verified `PRF-XXX` records in [`research/README.md`](../research/README.md).
