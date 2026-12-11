# MineLoop CRM — System Design Specification

[← Root README](../README.md) · [IoT Code](../code/README.md) · [Final Reports](../report/README.md) · [Research & Proofs](../research/README.md)

---

## Purpose

This directory defines the architecture and design of the **Custom MineLoop CRM**—the batch-to-buyer traceability, quality-gating, and dispatch layer that connects on-site sludge processing to certified block sales.

> **Design Principle:** This specification is intentionally **tech-stack-agnostic** (frontend, backend, and database frameworks will be finalized during implementation) while locking in the domain workflows, data model, Quality Release Gate rules, and IoT/communications contracts.

---

## Core Modules & User Roles

| Role | Primary Responsibilities in the CRM |
| :--- | :--- |
| **Plant Operator** | Starts and monitors dewatering batches, reviews Raspberry Pi / ESP32 telemetry summaries, logs block pressing and Grade B curing runs, and resolves system alerts. |
| **QA / Lab Verifier** | Records moisture cross-checks and laboratory compression-strength test results, approving or rejecting batches at the **Quality Release Gate**. |
| **Dispatch / Sales Manager** | Manages buyer profiles, creates dispatch orders exclusively from `Released` block inventory, generates QR-linked dispatch slips, and triggers buyer updates. |
| **Buyer (Public QR View)** | Scans any block's QR code to open a read-only **QR Block Passport** verifying provenance, water recovery context, and strength certification—no login required. |

---

## Core Data Model

The CRM links every physical output back to its originating pit-sludge batch through eight core entities:

| Entity | Key Attributes | Relationships |
| :--- | :--- | :--- |
| **`Batches`** | `batch_id`, intake timestamp, flocculation log, dewatering status, cake-ready flag, operator ID | Parent to `WaterTelemetry` and `Blocks` |
| **`WaterTelemetry`** | `telemetry_id`, `batch_id`, timestamp, Grade A / B / C volumes (from flowless weight-drop accounting), turbidity health status, fail-safe events | Belongs to `Batches`; ingested from [Raspberry Pi Hub](../code/README.md) |
| **`Blocks`** | `block_id` / lot ID, `batch_id`, `product_line_id` (cement / geopolymer), product class (landscaping / masonry / paver, set after testing), press force, mass & density inspection record, Grade B curing log, `qr_token`, `status` (`Pressed`, `Curing`, `PendingTest`, `Released`, `Held`, `Dispatched`) | Belongs to `Batches`; linked to `QualityTests` and `Orders` |
| **`QualityTests`** | `test_id`, `block_id` / lot ID, test date, compression-strength outcome (`Pass` / `Fail`), verifier ID, lab certificate / proof link | Governs `Blocks.status` transition |
| **`Buyers`** | `buyer_id`, organization/contact name, delivery site, SMS phone number, WhatsApp notification preference | Parent to `Orders` |
| **`Orders`** | `order_id`, `buyer_id`, list of assigned `Released` block IDs, dispatch slip ID, delivery code, dispatch timestamp, SMS/WhatsApp delivery status | References `Buyers` and `Released` `Blocks` only |
| **`ProductLines`** | `product_line_id`, binder type (cement / geopolymer), current trial recipe reference (`PRF-XXX`), active flag | Parent to `Blocks` |
| **`StageRecords`** | `record_id`, lot ID, stage (`Pressed`, `Curing`, `PendingTest`, `Released`, `Held`, `Dispatched`), timestamp, actor, evidence photo link, hash of this record chained to the previous record's hash | Append-only audit chain behind each `Blocks.status` change |

---

## Quality Release Gate State Machine

Every block lot follows a strict, non-bypassable release lifecycle so untested or failing blocks can never reach buyers:

```mermaid
stateDiagram-v2
    [*] --> Pressed
    Pressed --> Curing: Shade curing with Grade B water
    Curing --> PendingTest: Curing period complete
    PendingTest --> Released: Compression strength pass
    PendingTest --> Held: Compression strength fail
    Released --> Dispatched: Assigned to buyer order
    Held --> [*]: Blocked from dispatch
```

### Enforcement Rules
- **Order Selection Guard:** The dispatch module may only select blocks whose status is `Released`.
- **Mandatory Lab Verification:** Transitioning from `PendingTest` to `Released` requires a recorded `Pass` entry in `QualityTests` linked to an accredited or logged compression test.
- **Audit Trail:** `Held` blocks remain permanently traceable for root-cause analysis and cannot be silently edited into `Released`.

---

## QR Block Passport Design

Scanning a block's unique QR code resolves a public, read-only passport displaying:

- **Block & Batch Identity:** Unique lot code (site, date, sequence and product-line letter, e.g. `ML-SITE-YYMMDD-NN-C` for cement or `-G` for geopolymer), parent batch ID, and production date.
- **Product Line & Class:** Binder line and the product class the lot qualified for after testing.
- **Circular Water Context:** Confirmation of closed-loop processing, Grade A / B / C water recovery breakdown for the parent batch, and Grade B curing verification.
- **Physical & Strength Verification:** Logged press inspection data, laboratory compression-strength verification result, and current status (`Released` / `Dispatched`).
- **Tamper Evidence:** Hashes of the lot's stage records, so any later edit to its history is detectable.
- **Estimated CO₂ per Block:** Calculated from cited emission factors (marked as an estimate until the factors are `Verified` proofs).
- **Proof Traceability:** Optional reference link to verified lab documentation archived under [`research/`](../research/README.md).

---

## IoT & Buyer Communications Integration

> The event contract between the hub and the CRM (event envelope, event types, sync and SMS-job rules) is in [System Design §10](../docs/SYSTEM-DESIGN.md#10-crm-integration) ([D-26](../docs/DECISIONS.md), [D-27](../docs/DECISIONS.md)).

1. **Inbound Edge Telemetry (`code/` → `crm/`):**
   - The **Raspberry Pi main hub** ([`code/README.md`](../code/README.md)) logs batch events, load-cell solids tracking, and Grade A/B/C water volumes locally first and synchronizes records into the CRM when connectivity is available—preventing data loss during quarry network outages.
2. **Outbound Buyer Notifications (`crm/` → Buyers):**
   - **WhatsApp Notifications:** Sends order confirmation, dispatch slip details, and QR Block Passport links over WhatsApp when internet access is available.
   - **GSM / SMS Fallback & Updates:** Sends concise order and dispatch alerts over SMS—capable of routing directly through the Raspberry Pi's Neoway M590 GSM modem ([`send_sms.py`](../code/send_sms.py)) when operating offline at remote sites.
   - **Centralized Notification Config (Planned Migration):** SMS recipient numbers and alert routing—currently configured locally via `.env` (`MINELOOP_SMS_TO`) for standalone `send_sms.py` runs—will migrate into CRM configuration so plant operators and buyer contacts are managed centrally.

---

## Operator Experience (Planned)

- **Voice-first entry with photo proof:** Operators can speak batch and pressing entries and photograph instrument displays as evidence. Browser voice input usually needs internet, so typed entry always remains available.
- **Buyer matching:** Suggest buyers whose product-class needs match `Released` lots near them.

## Planned Analytics

Deferred until enough paired production and test data exist ([D-19](../docs/DECISIONS.md)); both run locally:

- **Batch-health check:** Flags dewatering or grading runs that behave unlike earlier good batches.
- **Strength forecast:** Estimates likely lot strength from batch and mix records, to plan testing. It never replaces the Release Gate test.

---

## Planned Directory Layout

| Path | Status | Description |
| :--- | :--- | :--- |
| `docs/` | *(Planned)* | Wireframes, QR passport mockups, and API/event contracts. |
| `schema/` | *(Planned)* | Database schema definitions and state-transition constraints. |
| `app/` | *(Planned)* | Custom CRM web interface, QR passport viewer, and dispatch workflows. |
| `integrations/` | *(Planned)* | Raspberry Pi telemetry ingestion adapter and SMS/WhatsApp dispatch connectors. |
