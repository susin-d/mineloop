# MineLoop — Closed-Loop M-Sand Sludge Recycling System

> An on-site, closed-loop sludge valorisation system that converts manufactured-sand (M-sand) washing pit waste into **graded reusable process water** and **quality-certified, QR-traceable building blocks**.

---

## Executive Summary

### The Problem

Across India and global quarrying hubs, M-sand washing plants continuously accumulate dense, fine-particle mineral sludge inside settling pits. To keep operations running, plants routinely hire excavators (JCBs) and tipper trucks to dig out and haul wet sludge off-site for dumping. This creates a recurring disposal cost while wasting two valuable inputs: **recoverable process water** and **usable mineral fines**.

### The Solution

**MineLoop** operates directly beside the settling pit, transforming a single wet waste stream into two traceable, value-generating outputs:

1. **Graded Reusable Water:** Filtrate is continuously monitored for clarity and automatically sorted into three operational tiers:
   - **Grade A:** Clean enough to return directly to plant M-sand washing.
   - **Grade B:** Routed for site dust suppression and block curing.
   - **Grade C:** Automatically recirculated back for re-filtration.
2. **Quality-Certified Paving & Building Blocks:** Dewatered mineral cake is blended with quarry dust and a binder (cement or geopolymer), pressed into blocks, cured using recovered Grade B water, verified through compression-strength testing, and dispatched with a **QR-linked digital passport**.

---

## End-to-End Process Architecture

MineLoop runs as an integrated four-stage closed-loop workflow—combining automated dewatering, real-time optical water grading, closed-loop block production, and edge-to-buyer digital traceability.

```mermaid
flowchart TD
    SLUDGE["M-Sand Settling-Pit Sludge"] --> S1_FEED["Stage 1: Screened Intake & PAM Flocculation"]
    S1_FEED --> S1_BAG["Geotextile Dewatering Bag & Load-Cell Tracking"]

    %% Water Stream
    S1_BAG -->|"Recovered Filtrate"| S2_CELL["Stage 2: Inline Optical Turbidity Sensing"]
    S2_CELL --> S2_SORT{"Automated 3-Way Diverter (Fail-Safe to Grade C)"}
    S2_SORT -->|"Grade A"| USE_A["Plant M-Sand Washing"]
    S2_SORT -->|"Grade B"| USE_B["Dust Control & Block Curing"]
    S2_SORT -->|"Grade C"| S1_BAG

    %% Solid Cake Stream
    S1_BAG -->|"Dewatered Sludge Cake"| S3_MIX["Stage 3: Cake + Quarry Dust + Binder (Cement or Geopolymer)"]
    S3_MIX --> S3_PRESS["Block Pressing & Physical Inspection"]
    S3_PRESS --> S3_CURE["Shade Curing with Recovered Grade B Water"]
    USE_B -.->|"Closed-Loop Curing"| S3_CURE
    S3_CURE --> S3_TEST{"Compression Strength Release Gate"}
    S3_TEST -->|"Pass"| REL["Status: RELEASED — QR Passport & Buyer Dispatch"]
    S3_TEST -->|"Fail"| HOLD["Status: HELD — Blocked from Dispatch"]

    %% Control & Digital Layer
    S4_HUB["Stage 4: Site Hub + ESP32 Backup & IoT Nodes"] -.->|"Control & Telemetry"| S1_BAG
    S4_HUB -.->|"Grading & Fail-Safe"| S2_CELL
    S4_HUB -->|"Offline Alerts & Updates"| S4_SMS["GSM SMS Cellular Alerts"]
    S4_HUB -->|"Batch & Quality Data"| S4_CRM["Custom MineLoop CRM — QR Passports, SMS & WhatsApp"]
    S4_CRM -.->|"Release Gating"| REL
```

---

## Four-Stage System Breakdown

### 1. Automated Dewatering
- **Screened Intake & Level Protection:** Pit sludge is screened to keep out coarse debris and transferred into a feed vessel protected by automated level shutoff.
- **Controlled Flocculation:** Anionic polyacrylamide (PAM) flocculant—tuned via site jar testing—is dosed and gently mixed to aggregate fine mineral particles without shearing flocs.
- **Geotextile Filtration & Real-Time Solids Tracking:** Flocculated slurry drains by gravity through a dewatering bag over a drainage bed. Integrated load cells monitor bag mass continuously to track cake dewatering progress in real time and flag readiness for block pressing.

### 2. Optical Water Grading & Fail-Safe Routing
- **Inline Optical Sensing:** Filtrate flows through a bubble-free inline measurement chamber fitted with an optical turbidity sensor calibrated against a laboratory turbidimeter. The bench prototype uses an available analog turbidity module; the final field sensor design is under evaluation ([D-13](docs/DECISIONS.md)).
- **Debounced Three-Tier Sorting:** Readings are filtered and stabilized before switching an automated diverter valve across **Grade A** (washing reuse), **Grade B** (dust control and curing), and **Grade C** (recirculation).
- **Zero-Contamination Fail-Safe:** On startup, sensor disconnection or fault, frozen telemetry, fill timeout, or emergency stop, the system automatically locks routing to **Grade C**, cuts feed pumping, raises an alert, and requires manual operator reset—ensuring turbid water never contaminates clean reuse storage.

### 3. Sludge-to-Block Production & Certification
- **Mineral Valorisation Mix:** Dewatered sludge cake is combined with quarry dust and a binder to form a semi-dry structural mix. MineLoop runs **two binder product lines**: Ordinary Portland Cement (OPC) and a cement-free **geopolymer** binder (fly ash and/or GGBS with an alkaline activator), with proportions set by recorded trials ([D-10](docs/DECISIONS.md)).
- **Product Class by Test:** Each lot is classed as a landscaping block, masonry block (IS 2185-1) or paver (IS 15658) according to the strength it actually achieves ([D-11](docs/DECISIONS.md)).
- **Pressing & Closed-Loop Curing:** Blocks are pressed with logged physical inspection data (press force, mass, and density) and shade-cured using recovered **Grade B** water—eliminating fresh water demand in the curing yard.
- **QR Digital Passport & Release Gate:** Every block receives a unique batch-linked identifier and QR code. Blocks only move from **Curing** to **Released** after passing compression-strength verification; failing batches remain **Held** and cannot be dispatched.

### 4. Edge Control, Custom CRM & Offline Communications
- **Dual-Tier Edge Control Architecture:**
  - **Site Hub (a laptop today, [D-53](docs/DECISIONS.md)):** Orchestrates system supervision, local live dashboard hosting, data logging, cloud sync, and cellular SMS messaging.
  - **ESP32 (Backup & Distributed IoT):** Provides redundant failover control alongside distributed IoT sensing and actuation across field stations.
- **Flowless Water Volume Accounting:** Instead of mechanical flow meters that clog in fine quarry slurry, recovered water volume is credited directly to the active water grade using continuous load-cell weight drops.
- **Offline-Resilient GSM SMS:** Direct cellular SMS integration enables reliable operator notifications (faults, fail-safe trips, batch-ready status) and buyer updates even at remote quarries with weak or absent internet connectivity.
- **Custom MineLoop CRM:** A dedicated batch-to-buyer CRM (`crm/`) links dewatering telemetry, block production records, and lab strength results into scannable **QR Block Passports**, enforces the **Quality Release Gate**, and triggers **SMS and WhatsApp** dispatch notifications to buyers.

---

## Economics & Sustainability Impact

MineLoop turns quarry waste management from a recurring operational drain into a circular, revenue-backed workflow:

| Value Driver | Operational & Financial Impact |
| :--- | :--- |
| **Hauling Cost Elimination** | Reduces or eliminates recurring JCB excavation and tipper-truck contracts used to dump wet settling-pit sludge off-site. |
| **Freshwater Conservation** | Recovers graded process water directly on-site for sand washing, dust suppression, and block curing—lowering fresh makeup-water draw. |
| **New Revenue Stream** | Converts previously discarded mineral fines into quality-certified, QR-traceable paving and building blocks ready for local construction markets. |
| **Circularity & Compliance** | Minimizes unmanaged off-site sludge dumping while giving plant operators and buyers auditable batch-to-block quality provenance. |

---

## Quality Assurance & Operational Resilience

Built for dusty, remote, high-uptime quarry environments, MineLoop layers process verification with hardware-first safety:

- **Calibrated Process Verification:** Flocculant dosing is calibrated via site jar testing, inline turbidity sensing is referenced against laboratory turbidimeters, cake moisture is cross-checked against oven-dry samples, and outgoing blocks must pass compression-strength gating prior to release.
- **Fail-Safe Water Isolation:** Any sensor anomaly, controller fault, or emergency stop defaults water routing to **Grade C** recirculation and halts sludge pumping until cleared by an operator.
- **Hardware Safety & Controller Redundancy:** Physical emergency-stop power isolation works independently of software, while the **site hub + ESP32** architecture adds failover resilience alongside distributed IoT station control.
- **Connectivity-Independent Operation:** Local logging, local dashboard supervision, and **GSM cellular SMS** keep monitoring, alerts, and notifications running regardless of Wi-Fi or broadband reliability.

---

## Repository Structure

```text
.
├── code/        # IoT edge & microcontroller code (site hub, ESP32 nodes, GSM SMS utility)
│   ├── README.md
│   ├── BENCH-WIRING.md  # Bench prototype wiring (draft)
│   ├── hub/          # Rust hub for the laptop and Raspberry Pi
│   ├── station1/     # Station 1 (dewatering): Arduino Mega sketch
│   ├── station2/     # Station 2 (grading): Arduino Uno sketches
│   ├── station3/     # Station 3 (pit): NodeMCU (ESP8266) pit node
│   └── gsm/          # Rust GSM SMS tool (Neoway M590 serial modem)
├── components/  # Hardware, sensor, actuator, and process component inventory & roles
│   └── README.md
├── crm/         # Custom MineLoop CRM design (data model, QR Passports, Release Gate, SMS/WhatsApp)
│   └── README.md
├── docs/        # Team handoff, decision log, test plan, glossary
│   ├── HANDOFF.md
│   ├── SYSTEM-DESIGN.md
│   ├── DECISIONS.md
│   ├── TEST-PLAN.md
│   └── GLOSSARY.md
├── report/      # Final reports linked directly to verified proofs in research/
│   └── README.md
├── research/    # Research rules, verified statistics, lab/calibration logs, and field proofs
│   └── README.md
└── README.md    # Project overview
```

| Folder | Documentation | Scope |
| :--- | :--- | :--- |
| `code/` | [`code/README.md`](code/README.md) | IoT control architecture (site hub + ESP32) and the hub, station boards and GSM parts |
| `components/` | [`components/README.md`](components/README.md) | Authoritative list of hardware, sensor, actuator, and process components and their roles |
| `docs/` | [`docs/HANDOFF.md`](docs/HANDOFF.md) | Current status, open decisions, next tasks, [system design](docs/SYSTEM-DESIGN.md), [decision log](docs/DECISIONS.md), [test plan](docs/TEST-PLAN.md) and [glossary](docs/GLOSSARY.md) |
| `crm/` | [`crm/README.md`](crm/README.md) | Custom MineLoop CRM design, data entities, QR Block Passport, and Quality Release Gate |
| `report/` | [`report/README.md`](report/README.md) | Final report index, claim-to-proof citation rules (`../research/`), and pre-publish checklist |
| `research/` | [`research/README.md`](research/README.md) | Research & evidence rules, proof tracks, and Master Proof Index (`PRF-XXX`) |

> **Note on GSM SMS:** [`mineloop-sms`](code/gsm/README.md) (Rust) provides a serial AT-command interface for sending GSM-03.38 SMS alerts through a Neoway M590 cellular modem, supporting offline quarry fault notifications and buyer dispatch updates from the site hub.
