# MineLoop — System Design

[← Handoff](HANDOFF.md) · [Root README](../README.md) · [Decision Log](DECISIONS.md) · [CRM Spec](../crm/README.md) · [Code](../code/README.md) · [Bench Wiring](../code/BENCH-WIRING.md) · [Bench Programs](../code/bench/README.md)

---

> **Status:** draft, 2026-12-11 (pit node added the same day). This page ties the whole system together: the process, the controllers, the hub, the CRM and the messages between them. Detailed specs stay in their own files and are linked, not copied. Following the scale policy ([D-16](DECISIONS.md)), it holds **no** sizes, thresholds, doses, mix ratios or costs: those live in dated test records under [`research/`](../research/README.md) or in local configuration ([D-25](DECISIONS.md)).

## Contents

1. [System at a glance](#1-system-at-a-glance)
2. [Process stations](#2-process-stations)
3. [Control architecture](#3-control-architecture)
4. [Devices and links](#4-devices-and-links)
5. [Messages between devices](#5-messages-between-devices)
6. [Batch lifecycle on the hub](#6-batch-lifecycle-on-the-hub)
7. [Water grading and water accounting](#7-water-grading-and-water-accounting)
8. [Safety and fail-safe behaviour](#8-safety-and-fail-safe-behaviour)
9. [Data on the hub](#9-data-on-the-hub)
10. [CRM integration](#10-crm-integration)
11. [End-to-end flow: pit to buyer](#11-end-to-end-flow-pit-to-buyer)
12. [Deployment: bench and field](#12-deployment-bench-and-field)
13. [Implementation status](#13-implementation-status)
14. [Open items](#14-open-items)

---

## 1. System at a glance

MineLoop has four layers. Each layer owns one kind of truth, and no layer reaches past the one next to it.

| Layer | Owns | Runs on |
| :--- | :--- | :--- |
| **Process** | The physical sludge, water, cake and blocks | Stations 1–3 on site |
| **Station control** | Real-time sensing, actuation and *local safety* | Microcontroller nodes (bench: NodeMCU, Mega, Uno; field: ESP32) |
| **Site hub** | Batch logic, water accounting, operator dashboard, local log, SMS, sync | Laptop ([D-53](DECISIONS.md)) |
| **Business** | Block lots, quality release, buyers, orders, QR passports, buyer messages | Custom MineLoop CRM ([`crm/`](../crm/README.md)) |

```mermaid
flowchart LR
    subgraph SITE["On site"]
        direction TB
        subgraph PROC["Process"]
            S1["Station 1<br/>Dewatering"]
            S2["Station 2<br/>Water grading"]
            S3["Station 3<br/>Blocks"]
        end
        subgraph CTRL["Station control"]
            PIT["Pit node<br/>pump + level"]
            ST1["Station 1 node<br/>load cells, button, e-stop sense"]
            ST2["Station 2 node<br/>turbidity, outlet servo"]
        end
        HUB["Site hub<br/>batch logic · water accounting<br/>dashboard · local log · outbox"]
        GSM["GSM modem"]
        OP["Operator<br/>(laptop / phone)"]
    end
    subgraph CLOUD["Business"]
        CRM["MineLoop CRM<br/>lots · release gate · orders · passports"]
    end
    QA["QA / lab"]
    DISP["Dispatch"]
    BUYER["Buyer"]

    PIT --- S1
    ST1 --- S1
    ST2 --- S2
    PIT <-->|"Wi-Fi"| HUB
    ST1 <-->|"USB serial"| HUB
    ST2 <-->|"USB serial"| HUB
    OP <-->|"local dashboard"| HUB
    HUB -->|"UART"| GSM
    HUB -->|"events when online"| CRM
    CRM -->|"SMS jobs"| HUB
    S3 -.->|"lots recorded by operator"| CRM
    QA -->|"strength results"| CRM
    DISP -->|"orders"| CRM
    CRM -->|"WhatsApp / SMS, QR passport"| BUYER
    GSM -->|"SMS alerts"| OP
```

**Design rules that shape everything below**

- **Nodes own safety.** Each node reaches its safe state by itself (pump off, outlet to Grade C) when the hub falls silent or a sensor fails ([D-03](DECISIONS.md), [D-15](DECISIONS.md)). The emergency stop is wired into pump power and needs no software.
- **The hub owns the batch.** Batch state, water totals and the operator workflow live on the hub, which works with no internet at all.
- **The CRM owns the product.** Block lots, test results, release status, buyers and orders live in the CRM. The CRM never commands site hardware ([D-27](DECISIONS.md)).
- **Offline first.** The hub records everything locally and forwards it later as an append-only event stream ([D-26](DECISIONS.md)). Losing the internet never stops the plant or loses data.

---

## 2. Process stations

| Station | What happens | Measured | Actuated | Record it produces |
| :--- | :--- | :--- | :--- | :--- |
| **Pit + Station 1 — Dewatering** | Sludge is pumped from the pit vessel to a feed vessel, dosed with flocculant (dose from the jar test, T-06), and drained through a geotextile bag on a drainage bed. | Feed level (probe), bag weight (load cells) | Feed pump (relay) | Batch: sludge in, dose, weight curve, cake-ready time |
| **Station 2 — Water grading** | Filtrate is graded for turbidity and an outlet routes it to Grade A, B or C. | Turbidity (sensor, or lab nephelometer in manual mode, [D-24](DECISIONS.md)) | Outlet servo / diverter | Grade decisions, litres per grade |
| **Station 3 — Blocks** | Cake is mixed with quarry dust and a binder (cement or geopolymer line, [D-10](DECISIONS.md)), pressed, cured with Grade B water and strength-tested. | Block mass, dimensions, press reading, test result | Press (manual / lab) | Block lot, inspection, curing log, test result |

Grade A returns to sand washing, Grade B goes to dust control and block curing, Grade C goes back through the bag. Station 3 is recorded by people in the CRM, not by a controller (operator voice/photo entry, [D-20](DECISIONS.md)).

---

## 3. Control architecture

| Role | Bench prototype (now) | Field target |
| :--- | :--- | :--- |
| Site hub | Laptop ([D-53](DECISIONS.md)) | Open (O-09); the same hub program |
| Pit node: pump relay, level probe | NodeMCU (ESP8266), Wi-Fi | ESP32 |
| Station 1 node: load cells, operator button, e-stop sense, alarm | Arduino Mega, USB serial | ESP32 |
| Station 2 node: turbidity, outlet | Arduino Uno, USB serial | ESP32 |
| Backup controller (takes over safety if the hub fails) | Not on the bench: each node's own watchdog covers it | ESP32 (planned) |
| Offline messaging | Neoway M590E GSM modem on a USB-serial adapter | Same |

The bench uses boards already in hand ([D-12](DECISIONS.md)); the field version keeps the same hub-and-node pattern with ESP32 nodes (open: O-02). Because the patterns match, the hub software and the messages in section 5 carry over; only the node firmware changes.

---

## 4. Devices and links

```mermaid
flowchart TB
    HUB["Laptop<br/>hub program + dashboard"]
    UNO["Arduino Uno<br/>Station 2"]
    MEGA["Arduino Mega<br/>Station 1"]
    NODE["NodeMCU<br/>pit node"]
    MODEM["Neoway M590E<br/>GSM modem"]
    CRM["MineLoop CRM"]

    HUB <-->|"USB serial 9600: grade commands, heartbeat"| UNO
    HUB <-->|"USB serial: weight, button, e-stop, heartbeat (planned)"| MEGA
    NODE <-->|"HTTP poll every second over Wi-Fi"| HUB
    HUB -->|"AT commands through a USB-serial adapter"| MODEM
    HUB -->|"HTTPS event push (hub agent, crm/iot)"| CRM
    CRM -->|"SMS job list, fetched by the hub agent"| HUB
```

Wiring and power for each board: [`code/BENCH-WIRING.md`](../code/BENCH-WIRING.md). Power rules in short: the laptop runs on its own charger; the Arduinos take power and data over USB from the laptop; the servo has its own 5 V supply with a common ground; the pump and the GSM modem run from 12 V; the e-stop sits in the pump's 12 V line.

---

## 5. Messages between devices

All links are plain text or JSON so they can be read in a serial monitor or browser while debugging.

### 5.1 Hub ↔ Station 2 (Uno) — implemented

USB serial, 9600 baud. Hub sends one character: `A`, `B` or `C` to move the outlet, `H` as a heartbeat every second. The Uno answers `READY`, `OUTLET X`, `LINK OK` and `FAULT LINK_LOST`, and moves to Grade C on its own after 5 s without any message. Full table: [`code/bench/README.md`](../code/bench/README.md#hub--uno-serial-protocol-uno_graderino).

When a turbidity sensor is fitted, the Uno will also send `NTU <value> <status>` once a second, and the hub will make the grade decision from that instead of the operator's entry. The outlet commands stay the same.

### 5.2 Hub ↔ Station 1 (Mega) — planned

USB serial, one line per message ([D-28](DECISIONS.md), open until the code is written):

| Direction | Message | Meaning |
| :--- | :--- | :--- |
| Mega → Hub | `W <grams> <seq>` | Filtered bag weight, once a second, with a counter so the hub can spot frozen data. |
| Mega → Hub | `BTN` | Operator pressed the restart / next-step button. |
| Mega → Hub | `ESTOP 1` / `ESTOP 0` | E-stop sense contact opened / closed. |
| Mega → Hub | `FAULT <code>` | Load cell not responding, reading out of range. |
| Hub → Mega | `H` | Heartbeat every second; silence beyond the watchdog → alarm on. |
| Hub → Mega | `ALARM 1` / `ALARM 0` | Alarm light on or off. |
| Hub → Mega | `TARE` | Zero the scale (only allowed outside a running batch). |

### 5.3 Hub ↔ Pit node (NodeMCU) — implemented ([D-29](DECISIONS.md))

The node is the client so the hub never needs to find it on the network. Every second it calls `GET /node/pit` on the hub with its level-probe state and current pump state, and gets back `{"pump": "run"}` or `{"pump": "stop"}`. The node switches the pump **off** by itself when the level probe reads full, when the hub answers `stop`, or when it has had no good answer for longer than its watchdog. It never starts the pump on its own.

### 5.4 Hub → GSM modem

UART AT commands, using the logic in [`code/send_sms.py`](../code/send_sms.py) (pre-flight checks, GSM 03.38 single-part text). Messages to send come from the hub's alert rules and from the CRM's SMS job list (section 10.5). No live SMS is sent during development without explicit approval ([`AGENTS.md`](../AGENTS.md)).

### 5.5 Hub ↔ operator

A web dashboard served by the hub on the site hotspot (implemented for Station 2 in [`code/bench/hub/`](../code/bench/hub/mineloop_hub.py)). It works with no internet. It will grow to show the batch state, weight curve, water per grade, faults, and the buttons for each batch step.

---

## 6. Batch lifecycle on the hub

One batch is one load of sludge, from filling the feed vessel to a pressable cake. The hub runs this state machine; nodes only report and act.

```mermaid
stateDiagram-v2
    [*] --> SAFE: power-up
    SAFE --> IDLE: operator restart, no fault present
    IDLE --> FILL: start batch (new batch ID)
    FILL --> DOSE: level probe full
    DOSE --> BAG_FILL: operator confirms dose added
    BAG_FILL --> DRAIN: operator confirms feed vessel empty
    DRAIN --> READY: cake-ready condition holds
    DRAIN --> CLOSED: operator ends batch early
    READY --> CLOSED: batch record sent to outbox
    CLOSED --> IDLE
    FILL --> SAFE: fault / fill timeout / e-stop
    DOSE --> SAFE: fault / e-stop
    BAG_FILL --> SAFE: fault / e-stop
    DRAIN --> SAFE: fault / e-stop
    SAFE --> FILL: restart resumes interrupted batch
    SAFE --> DRAIN: restart resumes interrupted batch
```

- **Resume after a fault:** a restart returns to the interrupted step with its batch ID, start weight and water totals intact, so a fault mid-drain does not split one batch into two.
- **Cake-ready condition:** estimated from the weight curve (water lost against the solids that went in), confirmed against oven-dry samples (T-07). The rule and its parameters are set from test records, not fixed here.
- **Where the bench is today:** only the Station 2 part runs, in manual grading mode. The state machine above is the target for hub step 2 (section 13).

---

## 7. Water grading and water accounting

**Grade decision.**
- *Manual mode (bench now, [D-24](DECISIONS.md)):* the operator reads the lab nephelometer and enters the value; the hub applies the grade limits and commands the outlet. Every entry is logged with time and the source `manual`.
- *Sensor mode (planned):* the Station 2 node sends readings once a second; the hub smooths them (median), applies the limits, and moves the outlet only after a reading has stayed in a new grade for a set hold time, so it does not chatter at a boundary (T-03).
- *Limits:* two values, "A below" and "B up to", kept in local configuration on each site ([D-25](DECISIONS.md)) and taken from the latest grading test record.
- *Anything doubtful goes to C:* over-range, blank, unreadable, sensor fault, lost link.

**Litres per grade without a flow meter ([D-04](DECISIONS.md)).** During DRAIN, every drop in bag weight (beyond a noise deadband) is water that has just left the bag. The hub credits it to whichever grade the outlet was confirmed at during that interval; 1 kg is counted as 1 L. Rises in weight (someone leaning on the table) are ignored. The totals are checked against the weighed contents of each collection vessel (T-05).

---

## 8. Safety and fail-safe behaviour

| Event | Noticed by | Immediate response | To continue |
| :--- | :--- | :--- | :--- |
| Power-up of any board | That board | Pump off, outlet at C, alarm on | Operator restart |
| Hub silent (crash, cable, power) | Each node's watchdog | Pit node: pump off. Station 2: outlet to C. Station 1: alarm on | Hub back, operator restart |
| Node silent or sending frozen data | Hub | Batch to SAFE; outlet C; pump stop; SMS alert | Fix, operator restart |
| E-stop pressed | Hard-wired pump line (always); Station 1 sense input | Pump power cut physically; hub goes to SAFE | Release e-stop, operator restart |
| Feed vessel full | Pit node level probe | Pump off locally, then hub moves to DOSE | Normal flow |
| Pump runs too long without the level reached | Hub (fill timeout) | SAFE, pump stop, SMS alert | Clear blockage, restart |
| Turbidity sensor unplugged, saturated or out of range | Station 2 node / hub | Outlet to C, pump stop | Fix sensor, restart |
| Doubtful manual entry (blank, over range, not a number) | Hub | Outlet to C for that entry | Next valid entry |
| Load cell not responding | Station 1 node / hub | SAFE; water accounting paused | Fix, restart |
| Internet down | Hub | Nothing stops; events wait in the outbox; SMS still works | Automatic sync later |
| GSM send fails | Hub | Alert kept in the outbox and retried; shown on the dashboard | Automatic retry |

Every event in this table is also written to the hub log and the outbox as a `fault` event, so the CRM and the batch record show what happened and when.

---

## 9. Data on the hub

| Item | How it is made | Notes |
| :--- | :--- | :--- |
| **Site ID** | Set once in hub configuration | Short code; real quarry names stay out of the repo. |
| **Batch ID** | `BT-<SITE>-<YYMMDD>-<NN>`, made by the hub when a batch starts | `BT` keeps batch IDs distinct from block lot codes. |
| **Event ID** | Random UUID per event | Makes every send idempotent. |
| **Sequence number** | Counter per hub, never reused | Lets the CRM order events and see gaps. |
| **Time** | Network time when online; otherwise the hub clock with a `clock_synced: false` flag | Uptime is also sent, so times can be corrected later. |

**Storage.** The bench hub writes CSV files on the laptop (`grading_log.csv`, `pit_log.csv`). Hub step 2 moves to one SQLite file with two tables: `events` (the outbox, see 10.2) and `readings` (raw sensor data). CSV export stays for test records.

---

## 10. CRM integration

### 10.1 Who owns what

| Data | Created by | Lives in | Copied to |
| :--- | :--- | :--- | :--- |
| Batch, water totals, faults, weight curve | Hub | Hub (local), then CRM `Batches` / `WaterTelemetry` | QR passport |
| Block lot, press inspection, curing log | Operator in the CRM | CRM `Blocks`, `StageRecords` | QR passport |
| Strength test result | QA / lab verifier in the CRM | CRM `QualityTests` | QR passport |
| Release status | CRM release gate only ([D-09](DECISIONS.md)) | CRM `Blocks.status` | QR passport |
| Buyers, orders, dispatch | Dispatch in the CRM | CRM `Buyers`, `Orders` | Buyer messages |
| SMS sending | CRM creates jobs; hub's modem sends them | CRM job list → hub | Job status back to CRM |

Entity details: [`crm/README.md`](../crm/README.md).

### 10.2 Event outbox (hub → CRM)

The hub appends every meaningful change to an **outbox** and pushes it to the CRM in order when the internet is available ([D-26](DECISIONS.md)). Events are never edited or deleted on the hub; the CRM stores them and builds its records from them.

**Envelope (every event):**

```json
{
  "event_id": "uuid",
  "stream_id": "uuid",
  "seq": 1234,
  "site_id": "SITE",
  "hub_id": "hub-01",
  "type": "batch.started",
  "time": "2026-12-11T10:15:02+05:30",
  "clock_synced": true,
  "uptime_s": 5321,
  "batch_id": "BT-SITE-261211-01",
  "data": { }
}
```

**Event types (first set):**

| Type | `data` fields | CRM effect |
| :--- | :--- | :--- |
| `batch.started` | operator, start weight | New `Batches` row |
| `batch.dosed` | flocculant product, dose entered by operator | Batch flocculation log |
| `batch.bag_filled` | sludge mass into bag | Batch intake |
| `water.graded` | grade, source (`manual` / `sensor`), turbidity value or `over_range`, outlet confirmed (yes / no) | `WaterTelemetry` grading entry |
| `water.credited` | grade, litres in this interval | `WaterTelemetry` Grade A / B / C totals |
| `weight.sample` | weight, sent at a reduced rate (for example once a minute) | Weight curve for the passport |
| `fault` | code, node, response taken | Fail-safe event on the batch; alert |
| `fault.cleared` | code, operator who restarted | Closes the fault |
| `batch.ready` | estimated cake solids, drain duration | Batch cake-ready flag |
| `batch.closed` | final totals per grade, end reason | Batch closed; available to link to block lots |
| `sms.status` | job ID, sent / failed, modem reply | Updates the SMS job (10.5) |
| `pump.changed` | run / stop, reason | Pit pump history |
| `hub.status` | agent version, boards and their link state | Read-only device registry ([D-37](DECISIONS.md)) |

The full field list is the contract file [`crm/iot/contract/hub_events.schema.json`](../crm/iot/contract/hub_events.schema.json); the backend and the hub agent are both tested against it ([D-36](DECISIONS.md)).

**Sync rules**

- `stream_id` is made once per outbox file, so a new SD card can restart `seq` at 1 without clashing ([D-36](DECISIONS.md)).
- The hub sends events in `seq` order, in small batches, over HTTPS to `POST /api/v1/edge/events`, with a per-hub key from `crm/iot/config/hub.env`.
- The CRM answers with the highest `seq` it holds with no gap below it (`acked_seq`) and the missing ranges. The hub marks those as sent and resends the rest later, waiting longer after each failure. If the CRM reports less than before, the hub resends from there.
- Events whose data do not match the contract are stored as *quarantined* and still counted, so one bad event never blocks the hub.
- The CRM ignores any `event_id` it has already stored, so a resend never creates duplicates.
- A gap in `seq` makes the CRM ask for that range again rather than guess.

### 10.3 Linking blocks to batches

Block lots are created in the CRM when blocks are pressed, with the lot code `ML-SITE-YYMMDD-NN-C` / `-G` ([D-17](DECISIONS.md)). The operator picks the closed batch (or batches) whose cake went into the lot. From then on the lot's passport can show its parent batch's water recovery, curing with Grade B water, and fail-safe history.

### 10.4 Release gate

Unchanged from the CRM spec: `Pressed → Curing → PendingTest → Released / Held → Dispatched`. Only a recorded strength pass moves a lot to `Released`, only `Released` lots can go on an order, and every status change is an append-only stage record with a hash chained to the previous one ([`crm/README.md`](../crm/README.md#quality-release-gate-state-machine)).

### 10.5 Messages to people

- **Operator alerts** (faults, cake ready, fill timeout) are decided on the hub and sent by SMS through the modem, so they work with no internet.
- **Buyer messages** (order confirmed, dispatched, passport link) are created in the CRM. When the CRM can reach WhatsApp it sends them there. For SMS, the CRM adds a job to an **SMS job list** that the hub fetches (`GET /api/v1/edge/sms-jobs`, leased for 10 minutes), sends through the modem, and reports back with an `sms.status` event. The hub agent remembers job IDs it has sent, so a job is never sent twice.
- The CRM can send *messages* to the site, never *commands* to hardware ([D-27](DECISIONS.md)). Pumps and outlets answer only to the hub and the operator on site.

### 10.6 What the QR passport draws from

| Passport section | Source |
| :--- | :--- |
| Lot identity, product line, class | CRM `Blocks`, `ProductLines`, test result |
| Parent batch and production date | Linked `Batches` (from `batch.*` events) |
| Water recovery A / B / C | `water.credited` totals of the parent batch |
| Grade B curing | CRM curing log |
| Strength verification | CRM `QualityTests` and proof link |
| Tamper evidence | Hash chain of the lot's `StageRecords` |
| Estimated CO₂ | CRM calculation with cited factors ([D-18](DECISIONS.md)) |

### 10.7 Security and privacy

- Per-hub token and CRM address in the hub's `.env` (gitignored); HTTPS only.
- Buyer phone numbers stay in the CRM. The hub only receives them inside an SMS job and does not keep them after sending.
- Site and quarry identities use short codes in the repo and in event data shown publicly on passports.

---

## 11. End-to-end flow: pit to buyer

```mermaid
sequenceDiagram
    autonumber
    actor OP as Operator
    participant NODE as Station nodes
    participant HUB as Site hub
    participant CRM as MineLoop CRM
    actor QA as QA / lab
    actor DSP as Dispatch
    actor BUY as Buyer

    OP->>HUB: Start batch
    HUB->>NODE: Pump run (pit node)
    NODE-->>HUB: Level full, pump stopped
    OP->>HUB: Dose added, bag filled
    loop Every second during DRAIN
        NODE-->>HUB: Weight, turbidity or manual entry
        HUB->>NODE: Outlet A / B / C
        HUB->>HUB: Credit litres to current grade
    end
    HUB->>HUB: Cake ready, batch closed
    HUB-->>CRM: Outbox events (when online)
    OP->>CRM: Press blocks, create lot, link batch
    OP->>CRM: Curing log (Grade B water)
    QA->>CRM: Strength result
    CRM->>CRM: Release gate: Released or Held
    DSP->>CRM: Order from Released lots
    CRM-->>BUY: WhatsApp / SMS with passport link
    BUY->>CRM: Scan QR, view passport
```

---

## 12. Deployment: bench and field

**Bench (now).** One table. The laptop is the hub and shares a phone hotspot with the pit node. The Uno, the GSM modem's USB-serial adapter and later the Mega plug into the laptop by USB. The dashboard opens on the same laptop. The hub agent ([`crm/iot/`](../crm/iot/README.md)) can push to a CRM on the laptop or in the cloud; the hub's CSV files stay the local record.

**Field (target).** A hub computer, still to be chosen (O-09), sits in a sealed enclosure near the pit with the GSM modem and a local Wi-Fi access point; ESP32 nodes sit at each station. The CRM runs where buyers and QA can reach it, and the hub syncs to it whenever the site has internet.

The CRM runs on Next.js + FastAPI + Neon Postgres ([D-31](DECISIONS.md), resolves O-07). A laptop copy of the backend also fits for demos, because the hub talks to the CRM only through the event and SMS-job endpoints above.

---

## 13. Implementation status

| Part | State | Where |
| :--- | :--- | :--- |
| Station 2 outlet control (Uno), manual grading | Written; tested in practice mode | [`code/bench/uno_station2/`](../code/bench/uno_station2/) |
| Hub step 1: dashboard, grading, heartbeat, CSV log, autostart | Written; tested in practice mode | [`code/bench/hub/`](../code/bench/hub/) |
| Laptop-only dashboard (Web Serial) | Written; tested in practice mode | [`code/bench/laptop/`](../code/bench/laptop/) |
| GSM SMS utility | Available | [`code/send_sms.py`](../code/send_sms.py) |
| Station 1 node (Mega): load cells, button, e-stop sense | Planned (section 5.2) | — |
| Pit node (NodeMCU): pump relay, level probe; hub Run/Stop, level stop, fill timeout | Written; hub side tested in simulation, sketch not yet on hardware | [`code/bench/pit_node/`](../code/bench/pit_node/) |
| Hub step 2: batch state machine, water accounting, SQLite outbox, alerts | Planned (sections 6–9) | — |
| Turbidity sensor mode | Planned; needs a sensor (O-03) and calibration (T-02) | — |
| CRM backend: schema, release gate, passport, event ingest and SMS-job endpoints | Written and tested (SQLite tests; migrations checked on PostgreSQL 16); not yet deployed | [`crm/backend/`](../crm/backend/) |
| CRM frontend incl. read-only Site hubs page | Written; type-check, lint and build pass; not yet deployed | [`crm/frontend/`](../crm/frontend/) |
| CRM IoT part: hub agent, outbox, sync, SMS jobs, device configs | Written; tested end to end with hub step 1 in practice mode; not yet run on the bench laptop | [`crm/iot/`](../crm/iot/README.md) |
| ESP32 field nodes and backup controller | Planned (O-02) | — |

**Suggested build order:** hub step 1 on hardware → Station 1 node + weight in the hub → pit node → hub step 2 (state machine + accounting + outbox) → SMS alerts → CRM ingest + release gate + passport → sensor mode.

---

## 14. Open items

| ID | Question | Affects |
| :--- | :--- | :--- |
| O-02 | Field controllers: ESP32 nodes, or keep the bench split? | Node firmware (section 3) |
| O-09 | Which computer runs the hub in the field? | Sections 3, 12 |
| O-03 | Turbidity sensor model for sensor mode | Section 7, T-02 |
| O-05 | E-stop spare contact for the sense input | Section 8 |
| D-28 | Confirm the Station 1 and pit-node message formats while writing that code | Sections 5.2, 5.3 |
