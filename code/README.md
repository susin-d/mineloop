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
| **Site Hub** | **Laptop** ([D-53](../docs/DECISIONS.md)) | Process orchestration, local live dashboard hosting, persistent telemetry logging, synchronization with the [Custom MineLoop CRM](../crm/README.md), and cellular **GSM SMS** alerts & buyer updates. |
| **Backup & Distributed IoT Nodes** | **ESP32** | Redundant failover supervision alongside distributed field sensing and actuation—covering screened intake level shutoff, continuous load-cell dewatering tracking, flowless weight-based water volume accounting, inline optical turbidity grading, fail-safe-to-Grade-C diverter control, and hardware E-stop monitoring. |

---

## Bench Prototype

The bench prototype uses boards already in hand instead of ESP32 nodes ([D-12](../docs/DECISIONS.md)): a **hub** on the laptop or a Raspberry Pi ([D-53](../docs/DECISIONS.md), [D-61](../docs/DECISIONS.md)), a **NodeMCU** pit node, an **Arduino Mega** for Station 1 (dewatering) and an **Arduino Uno** for Station 2 (grading), plus the Neoway M590E modem. Wiring, power and safety behaviour are in [`BENCH-WIRING.md`](BENCH-WIRING.md) (draft).

---

## Layout

The code is split into five parts ([D-61](../docs/DECISIONS.md), [D-62](../docs/DECISIONS.md)); the board folders are named after the dashboard stations ([D-63](../docs/DECISIONS.md)). The two Rust parts share one Cargo workspace ([`Cargo.toml`](Cargo.toml)); build output goes to `code/target/` (gitignored).

| Path | Runs on | What it is |
| :--- | :--- | :--- |
| [`hub/`](hub/README.md) | Laptop (Windows) and Raspberry Pi | **Hub** in Rust (`mineloop-hub`): dashboard, USB monitor, Station 2 grading, pit pump control, logs for the CRM agent, firmware compile checks. |
| [`station1/`](station1/README.md) | Arduino Mega 2560 | **Station 1** (dewatering) sketch `mega_station1`: raw HX711 counts, stop and reset inputs. |
| [`station2/`](station2/README.md) | Arduino Uno | **Station 2** (grading) sketches: `uno_grader` (driven by the hub), `uno_ir_grader`, `uno_ntu_serial` (stand-alone) and `turbidity_test`. |
| [`station3/`](station3/README.md) | NodeMCU (ESP8266) | **Station 3** (pit) node `pit_node` and the shared `MineLoopPit` signing library. |
| [`gsm/`](gsm/README.md) | Hub machine | **GSM** in Rust (`mineloop-sms`): checked single-part SMS through the Neoway M590 modem, and a read-only modem status report for the hub. |
| [`BENCH-WIRING.md`](BENCH-WIRING.md) | — | Bench wiring, power and safety behaviour (draft). |
| [`diagrams/`](diagrams/bench/README.md) | — | Breadboard build sheets. |

The [CRM agent](../crm/iot/README.md) runs beside the hub as its own program and sends SMS through `mineloop-sms`.

```sh
cd code
cargo build --release      # mineloop-hub and mineloop-sms in code/target/release/
cargo test                 # local only: no serial ports, radios or SMS
```

---

## Engineering & Safety Conventions

- **Fail-Safe Defaults:** Any optical sensor fault, disconnected line, frozen reading, timeout, or emergency stop must default water routing to **Grade C** recirculation, cut sludge feed pumping, and require manual operator restart.
- **No Secrets or Personal Numbers in Code:** Keep phone numbers, SIM PINs, Wi-Fi credentials, and CRM API tokens in environment variables or untracked local config files—never hardcode production credentials in tracked source files.
- **Calibration Traceability:** Link any sensor calibration curves or field validation logs to verified `PRF-XXX` records in [`research/README.md`](../research/README.md).
