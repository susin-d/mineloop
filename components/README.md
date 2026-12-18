# MineLoop Components — Hardware, Process & Field Inventory

[← Root README](../README.md) · [IoT Code](../code/README.md) · [CRM Design](../crm/README.md) · [Research & Proofs](../research/README.md) · [Final Reports](../report/README.md)

---

## Purpose

This directory maintains the authoritative list of **MineLoop** physical, electronic, mechanical, and process components along with their operational roles across the four-stage closed-loop system.

> **Documentation Policy:** Keep component descriptions **scale-agnostic** until plant/batch sizing is formally finalized. Do not include unverified capacities, NTU thresholds, mix ratios, dimensions, cost figures, or deprecated prototype parts. Link any component calibration or validation records to verified `PRF-XXX` entries in [`research/README.md`](../research/README.md).

---

## 1. Compute, Control & Communications

| Component | System Stage | Role & Use | Status |
| :--- | :--- | :--- | :--- |
| **Laptop** *(Site Hub, [D-53](../docs/DECISIONS.md))* | Stage 4 — Edge Control | Runs process orchestration, hosts the local live operator dashboard, stores persistent telemetry logs, syncs batch/quality records with the [Custom MineLoop CRM](../crm/README.md), and dispatches cellular GSM SMS alerts and buyer updates. | `Active Architecture` |
| **ESP32** *(Backup & Distributed IoT Nodes)* | Stage 4 — Field Control | Provides redundant failover supervision alongside distributed field sensing and actuation across stations (level shutoff, load-cell tracking, turbidity grading, fail-safe diverter control, and E-stop monitoring). | `Active Architecture` |
| **Neoway M590 GSM Cellular Modem** | Stage 4 — Offline Comms | Serial cellular modem (`8-N-1` AT-command interface via a USB-to-serial adapter) driven by [`mineloop-sms`](../code/gsm/README.md) to send offline GSM-03.38 SMS operator alerts and buyer dispatch notifications. | `Active` |
| **Active SMS-Capable SIM Card** | Stage 4 — Offline Comms | Provides cellular network registration (`AT+CREG?`) and mobile-originated SMS capability for the Neoway M590 modem at remote quarry sites. *(Keep SIM PINs and phone numbers out of tracked files.)* | `Active` |
| **USB-to-Serial Adapter** | Stage 4 — Offline Comms | Connects the Neoway M590 GSM modem to the hub laptop for serial AT-command communication. Use 3.3 V logic. | `Active` |

---

## 2. Sensors & Safety Instrumentation

| Component | System Stage | Role & Use | Status |
| :--- | :--- | :--- | :--- |
| **Intake Level Sensor / Shutoff Switch** | Stage 1 — Dewatering | Monitors sludge level in the feed vessel and triggers automated level shutoff to prevent overflow. | `Active Architecture` |
| **Load Cells** *(Dewatering Bed / Bag Mass)* | Stage 1 & 2 — Dewatering & Water Accounting | Continuously track geotextile dewatering bag mass to monitor cake dewatering progress, flag pressing readiness, and compute **flowless water volume accounting** (crediting recovered water to the active grade via weight drops rather than clog-prone mechanical flow meters). | `Active Architecture` |
| **Inline Optical Turbidity Sensor** | Stage 2 — Optical Water Grading | Measures filtrate cloudiness inside a bubble-free measurement chamber to classify it into **Grade A**, **Grade B**, or **Grade C**, calibrated against a laboratory turbidimeter. Bench prototype uses an available analog turbidity module; final field sensor design is open ([D-13](../docs/DECISIONS.md)). | `Active Architecture` |
| **Optical Measurement Chamber** | Stage 2 — Optical Water Grading | Bubble-free inline flow cell housing the turbidity sensor to ensure stable, repeatable optical readings. | `Active Architecture` |
| **Hardware E-Stop (Emergency Stop) Switch** | Cross-Stage — Hardware Safety | Provides physical power isolation independent of software and signals the control layer; engagement forces water routing to **Grade C** recirculation, halts sludge feed pumping, and requires manual operator reset. | `Active Architecture` |

---

## 3. Process Equipment & Actuators

| Component | System Stage | Role & Use | Status |
| :--- | :--- | :--- | :--- |
| **Intake Debris Screen** | Stage 1 — Dewatering | Screens raw M-sand settling-pit sludge at intake to block coarse debris before entering the feed vessel. | `Active Architecture` |
| **Sludge Feed Vessel & Feed Pump** | Stage 1 — Dewatering | Holds screened slurry and feeds the flocculation/dewatering stage; automatically halted on level shutoff, optical sensor fault, frozen telemetry, timeout, or E-stop. | `Active Architecture` |
| **PAM Flocculant Dosing & Gentle Mixing Unit** | Stage 1 — Dewatering | Meters anionic polyacrylamide (PAM) flocculant (tuned via site jar testing) and gently mixes slurry to aggregate fine mineral particles without shearing flocs. | `Active Architecture` |
| **Geotextile Dewatering Bag & Drainage Bed** | Stage 1 — Dewatering | Gravity-filters flocculated slurry over a drainage bed, retaining dewatered mineral sludge cake while releasing filtrate to Stage 2 optical grading. | `Active Architecture` |
| **Automated 3-Way Diverter Valve** | Stage 2 — Optical Water Grading | Routes graded filtrate to **Grade A** (plant M-sand washing), **Grade B** (dust suppression & block curing), or **Grade C** (recirculation for re-filtration). Defaults to **Grade C** on startup, fault, or E-stop. | `Active Architecture` |
| **Block Mixer & Block Press** | Stage 3 — Block Production | Blends dewatered sludge cake with quarry dust and a binder (OPC or geopolymer) into a semi-dry mix and presses paving/building blocks while logging physical inspection data (press force, mass, density). | `Active Architecture` |
| **Shade Curing Yard / Grade B Curing Setup** | Stage 3 — Block Production | Cures pressed blocks using recovered **Grade B** water, eliminating freshwater demand during curing. | `Active Architecture` |
| **Compression-Strength Testing Apparatus** | Stage 3 — Quality Release Gate | Verifies block compression strength prior to transitioning batches from `PendingTest` to `Released` (or `Held` on failure) in the CRM. | `Active Architecture` |

---

## 4. Consumables & Traceability Inputs

| Component | System Stage | Role & Use | Status |
| :--- | :--- | :--- | :--- |
| **Anionic Polyacrylamide (PAM) Flocculant** | Stage 1 — Dewatering | Coagulates/flocculates fine mineral particles in pit sludge; dosing is calibrated per site via jar testing. | `Active Architecture` |
| **Quarry Dust** | Stage 3 — Block Production | Aggregate blended with dewatered mineral sludge cake. | `Active Architecture` |
| **Ordinary Portland Cement (OPC)** | Stage 3 — Block Production | Binder for the **cement product line** ([D-10](../docs/DECISIONS.md)). | `Active Architecture` |
| **Fly Ash and/or GGBS** | Stage 3 — Block Production | Precursor powders for the **geopolymer product line** ([D-10](../docs/DECISIONS.md)). | `Active Architecture` |
| **Alkaline Activator (Sodium Hydroxide + Sodium Silicate)** | Stage 3 — Block Production | Activates the geopolymer reaction. **Caustic:** handle with gloves and eye protection; add to water, never water to solid NaOH. | `Active Architecture` |
| **QR Block Passport Labels / Identifiers** | Stage 3 & 4 — Traceability | Unique batch-linked QR codes applied to blocks/lots, resolving to public read-only **QR Block Passports** in the [Custom MineLoop CRM](../crm/README.md). | `Active Architecture` |

---

## 5. Bench Prototype Parts

Parts in hand for the bench prototype ([D-12](../docs/DECISIONS.md)). Wiring is in [`code/BENCH-WIRING.md`](../code/BENCH-WIRING.md).

| Component | Role on the Bench | Status |
| :--- | :--- | :--- |
| **Laptop** | Hub: dashboard, CSV log, batch state machine and SMS (planned) | `Active` ([D-53](../docs/DECISIONS.md)) |
| **USB-to-Serial Adapter (3.3 V logic)** | Connects the GSM modem to the laptop | `Active` (confirm one is in hand) |
| **Raspberry Pi 3** | Earlier bench hub | `Deprecated` — replaced by the laptop ([D-53](../docs/DECISIONS.md)) |
| **NodeMCU** | Pit node: feed-pump relay and level probe | `Active` |
| **Arduino Mega** | Station 1: load cells via HX711, restart button, E-stop sense, alarm LED | `Active` |
| **Arduino Uno** | Station 2: turbidity sensor and outlet servo | `Active` (availability to confirm) |
| **Load Cell + HX711 Amplifier** | Bag weight for dewatering progress and water accounting. Bench: one 20 kg 4-wire bar-type cell ([D-30](../docs/DECISIONS.md)). | `Active` |
| **Analog Turbidity Sensor Module** | Bench water grading | `Active` (model to confirm) |
| **SG90 Servo** | Swings the outlet tube over Grade A / B / C jars | `Active` |
| **Relay Module** | Switches the feed pump | `Active` |
| **DC Submersible Pump** | Feed pump; gravity feed is the fallback ([D-14](../docs/DECISIONS.md)) | `Active` |
| **Screw-Terminal Level Probe** | Stops the pump at the feed-vessel level line | `Active` |
| **Emergency-Stop Switch** | Hard-wired cut of pump power | `Active` |
| **Neoway M590E GSM Modem** | Offline SMS (2G only; own power supply) | `Active` |
| **Turbine Flow Sensor** | Considered for water metering | `Deprecated` — replaced by load-cell accounting ([D-04](../docs/DECISIONS.md)) |

---

## How to Maintain This List

1. **Add new components** to the matching category table above (`Compute, Control & Communications`, `Sensors & Safety Instrumentation`, `Process Equipment & Actuators`, or `Consumables & Traceability Inputs`) with its **System Stage**, **Role & Use**, and **Status** (`Active`, `Active Architecture`, `Planned`, or `Deprecated`).
2. **Keep specifications honest and scale-agnostic:** Do not add unverified part ratings, capacities, NTU cutoffs, mix ratios, or prices. When a specific model or sensor is calibrated or field-validated, record the raw evidence under [`research/`](../research/README.md) and reference its `PRF-XXX` ID.
3. **Preserve fail-safe & architecture alignment:** Any new sensor, valve, or controller entry must reflect the **site hub + ESP32** dual-tier architecture and **fail-safe-to-Grade-C** safety rules defined in [`code/README.md`](../code/README.md).
4. **Update status rather than deleting history silently:** If a component is replaced, mark or remove it in alignment with [`AGENTS.md`](../AGENTS.md) so superseded parts are not accidentally reintroduced.
