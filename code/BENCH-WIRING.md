# MineLoop — Bench Prototype Wiring (Draft)

[← Code README](README.md) · [Handoff](../docs/HANDOFF.md) · [Decision Log](../docs/DECISIONS.md)


> **Hub (2026-12-16):** the hub is now the bench laptop, with a USB-serial adapter for the GSM modem ([D-53](../docs/DECISIONS.md)).
>
> **Build sheets:** the breadboard sheets drawn on 2026-12-14 (`code/diagrams/bench/`) were removed on 2026-12-17; they remain in Git history. This page is the wiring reference.
---

> **Status: Draft.** This wiring uses boards the team already has ([D-12](../docs/DECISIONS.md)). Items marked **Assumed** must be confirmed on the real parts before power-up. The field target architecture (site hub + ESP32 nodes) is described in [`README.md`](README.md).

## Assumptions to Confirm

| Item | Assumption | Open decision |
| :--- | :--- | :--- |
| GSM link | A USB-serial adapter with 3.3 V logic is available | O-04 |
| Station 2 board | An Arduino Uno is available in addition to the Mega | O-04 |
| Turbidity sensor | Common analog-output hobby module (VCC / GND / analog OUT) | O-03 |
| E-stop | Has a spare contact for the software sense line | O-05 |

---

## System Overview

| Board | Role | Link to hub |
| :--- | :--- | :--- |
| **Laptop** (hub) | Local dashboard, grading, CSV log; later the batch state machine, per-grade water totals (weight from Mega + grade from Uno) and SMS alerts | — |
| **NodeMCU** (pit node) | Drives the feed-pump relay; reads the level probe and stops the pump locally at the level line | Wi-Fi |
| **Arduino Mega** (Station 1) | Reads the load cell via HX711 and shows weight on a 2.4" TFT shield; tare button | USB serial |
| **Arduino Uno** (Station 2) | Reads the turbidity sensor; drives the servo that swings the outlet over the Grade A / B / C jars | USB serial |
| **Neoway M590E** GSM modem | Offline SMS alerts via [`mineloop-sms`](gsm/README.md) | USB-serial adapter |

---

## Laptop (Hub)

| Connection | Laptop side | Other side |
| :--- | :--- | :--- |
| Arduino Mega | USB port 1 | Mega USB (power and data) |
| Arduino Uno | USB port 2 | Uno USB (power and data) |
| USB-serial adapter | USB port 3 | Adapter USB |
| Pit node, operator phone | Phone hotspot | Wi-Fi (2.4 GHz) |

Use a powered USB hub if the laptop has fewer than three ports.

**USB-serial adapter → GSM modem**

| Adapter pin | Modem pin |
| :--- | :--- |
| TXD | RX |
| RXD | TX **through a 1 kΩ / 2 kΩ divider if the modem's TX is above 3.3 V** (measure it first) |
| GND | GND |
| VCC / 5V / 3V3 | Leave unconnected |

Set the adapter's logic-level switch or jumper to **3.3 V** if it has one.

**Laptop power:** keep the charger plugged in and turn off sleep. If the laptop sleeps, the hub goes silent: the Uno moves the outlet to Grade C and the NodeMCU pit node stops the pump.

---

## Neoway M590E GSM Modem

- Power it from its **own supply** (bench: the 12 V DC jack on the module board). **Never power it from the laptop or the adapter** — transmit bursts draw more current than USB can supply.
- The M590E is **2G only**. Use a SIM from an operator that still runs 2G service in the area.
- Common ground with the USB-serial adapter.

---

## NodeMCU — Pit Node

| NodeMCU pin | Connects to |
| :--- | :--- |
| D1 | Relay module IN |
| VIN / G | Relay module power |
| D2 and G | Level-probe screws (probe shorts through the sludge at the level line) |

**Relay drive:** the pit-node sketch switches active-LOW relay modules open-drain (pin LOW = on, pin released = off) so a 5 V module turns fully off from the 3.3 V NodeMCU ([D-29](../docs/DECISIONS.md)).

**Uno backup:** if the NodeMCU fails, an Arduino Uno running [`uno_pit`](station3/README.md#uno-backup--if-the-nodemcu-is-not-working) takes its place over USB to the hub: relay IN on D7, relay power from the Uno 5V/GND, probe on D2 and GND ([D-64](../docs/DECISIONS.md), [D-65](../docs/DECISIONS.md)).

**Pump power path:** 12 V supply + → **E-stop (normally-closed contact)** → relay COM → relay NO → pump +. Pump − → 12 V supply −. The E-stop cuts pump power directly, independent of any software ([D-15](../docs/DECISIONS.md)).

---

## Arduino Mega — Station 1 (Dewatering)

The bench Mega carries a 2.4" MCUFRIEND TFT shield, which plugs onto pins 2–9, A0–A4 and the power header. Everything else goes to the 2×18 double header at the far end. Mega pins are numbered 22, 23, 24 (no D prefix), as in [`mega_station1`](station1/mega_station1/mega_station1.ino).

| Mega pin (double header) | Connects to |
| :--- | :--- |
| 22 | HX711 DT |
| 23 | HX711 SCK |
| 5V (double-header end) / GND (other end) | HX711 VCC / GND |
| 24 | Tare button (momentary, to GND) |

This build has no E-stop sense input and no alarm LED; the E-stop protects the pumps through its hard-wired cut only.

**Bench uses one 4-wire (full-bridge, bar-type) load cell** ([D-30](../docs/DECISIONS.md)): red → E+, black → E−, green → A+, white → A− on the HX711 (confirm the colours on the cell's label or datasheet; sellers differ). One end of the bar is bolted to the base, the tray plate sits on the other end. If a cell gives a negative reading under load, swap A+ and A−. A field build with several cells joins them into one bridge.

Circuit diagrams for every station: [`docs/circuits`](../docs/circuits/README.md) ([Station 1](../docs/circuits/station1-mega-dewatering.svg), [Station 2](../docs/circuits/station2-uno-grading.svg), [Station 3](../docs/circuits/station3-pit-node.svg), [hub and GSM](../docs/circuits/hub-gsm-links.svg)).

---

## Arduino Uno — Station 2 (Grading)

| Uno pin | Connects to |
| :--- | :--- |
| 5V / GND | Turbidity sensor VCC / GND |
| A0 | Turbidity sensor analog OUT |
| D9 | SG90 servo signal |

**Servo power:** from a **separate 5 V supply** with a 470 µF capacitor across it, not from the Uno's 5 V pin. Tie all grounds together.

---

## Safety Behaviour (all boards)

- Every node goes to its safe state on its own if it hears nothing from the hub for longer than the configured watchdog timeout ([D-15](../docs/DECISIONS.md)):
  - NodeMCU: pump relay off.
  - Uno: outlet to **Grade C**.
  - Mega: keeps showing the weight; the hub flags it as stale.
- On startup, every board starts in the safe state and waits for the hub.
- Any fault needs a **manual operator restart** from the hub before the batch continues.
