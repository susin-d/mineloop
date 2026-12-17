# MineLoop CRM — System Design Specification

[← Root README](../README.md) · [IoT Code](../code/README.md) · [Final Reports](../report/README.md) · [Research & Proofs](../research/README.md)

---

## Purpose

This directory defines the architecture and design of the **Custom MineLoop CRM**—the batch-to-buyer traceability, quality-gating, and dispatch layer that connects on-site sludge processing to certified block sales.

> **Production Stack ([D-22](../docs/DECISIONS.md)–[D-25](../docs/DECISIONS.md)):** Cloud-hosted **Next.js (TypeScript) + Tailwind CSS** frontend, **FastAPI (Python)** backend with native `HttpOnly` JWT authentication, and **Neon (PostgreSQL database only, `aws-ap-southeast-1`)**, paired with S3-compatible evidence storage and a local SQLite offline sync & GSM SMS Outbox daemon on the hub laptop. All domain workflows, Quality Release Gate triggers, and SHA-256 `StageRecords` invariants are enforced at the database layer.

---

## Core Modules & User Roles

| Role | Primary Responsibilities in the CRM |
| :--- | :--- |
| **Plant Operator** | Starts and monitors dewatering batches, reviews site hub / ESP32 telemetry summaries, logs block pressing and Grade B curing runs, and resolves system alerts. |
| **QA / Lab Verifier** | Records moisture cross-checks and laboratory compression-strength test results, approving or rejecting batches at the **Quality Release Gate**. |
| **Dispatch / Sales Manager** | Manages buyer profiles, creates dispatch orders exclusively from `Released` block inventory, generates QR-linked dispatch slips, and triggers buyer updates. |
| **Buyer (Public QR View)** | Scans any block's QR code to open a read-only **QR Block Passport** verifying provenance, water recovery context, and strength certification—no login required. |

---

## Core Data Model

The CRM links every physical output back to its originating pit-sludge batch through eight core entities:

| Entity | Key Attributes | Relationships |
| :--- | :--- | :--- |
| **`Batches`** | `batch_id`, intake timestamp, flocculation log, dewatering status, cake-ready flag, operator ID | Parent to `WaterTelemetry` and `Blocks` |
| **`WaterTelemetry`** | `telemetry_id`, `batch_id`, timestamp, Grade A / B / C volumes (from flowless weight-drop accounting), turbidity health status, fail-safe events | Belongs to `Batches`; ingested from [site hub](../code/README.md) |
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

> The hub ↔ CRM link is built in [`iot/`](iot/README.md) to the event contract in [System Design §10](../docs/SYSTEM-DESIGN.md#10-crm-integration) ([D-26](../docs/DECISIONS.md), [D-27](../docs/DECISIONS.md), [D-36](../docs/DECISIONS.md), [D-37](../docs/DECISIONS.md)).

1. **Inbound hub events (`code/` → `crm/iot/` → `crm/backend/`):** the hub agent on the hub laptop keeps every batch, grading, water, pump, fault and status event in an append-only SQLite outbox and pushes it to `POST /api/v1/edge/events` when the site is online. The backend stores each event once, replies with the highest gap-free sequence number it holds, and builds `Batches`, `WaterTelemetry`, SMS job status and the read-only hub registry from the events. Nothing is lost or doubled through internet outages.
2. **Outbound buyer messages (`crm/` → buyers):**
   - **WhatsApp** (Cloud API, or a `wa.me` link) when online ([D-34](../docs/DECISIONS.md)).
   - **SMS** through the site's GSM modem: the backend adds a job; the hub agent fetches it from `GET /api/v1/edge/sms-jobs`, sends it with [`mineloop-sms`](../code/gsm/README.md) and reports the result as an `sms.status` event. Live sending is off until the team switches it on.
   - **Fault alerts** are sent on site by the hub itself, so they work with no internet; the CRM does not send its own late copy.
3. **No commands to hardware ([D-27](../docs/DECISIONS.md)):** the CRM's hub screens are read-only. Pumps and outlets answer only to the hub and the operator on site.

---

## Phone operator workflow

Install the updated backend dependencies and run `alembic upgrade head` from `crm/backend` before enabling this build. Run `npm ci` in `crm/frontend` and build the CRM against that API. Open `/operator` over HTTPS in Chrome, sign in, select the site and allow camera and microphone use. Regular phone logins default here. The Tamil / English button remembers the choice on this phone.

- **Lab** — Scan the passport QR or select a testing lot. Aim the rear camera at the instrument display. Tap Speak or use a shutter that sends Enter, Camera, AudioVolumeUp or F9 to the page. Say “Lot 3 cube 2 strength eighteen point five” or “Lot 3 cube 2 weight two point three four”. Confirm the spoken lot, cube, value and unit with “save” or “cancel”. A short number must match the selected lot or identify one testing lot. Tamil examples include “தொகுதி 3 கியூப் 2 வலிமை 18.5”, “சேமி” and “ரத்து”.
- **Proof and verification** — Voice strength capture takes one photo on confirmation. Check the preview during Undo. Frame only the display. Select a saved strength and class before “Lot 3 released”. This records the verifier’s Pass and publishes that reading and photo on the public QR passport. “Lot 3 hold” records Fail. Only a QA verifier or organization admin can save readings and evaluate lots.
- **Yard** — Choose batch and binder, say “Blocks twenty”, then mark pressed. Select a lot to start curing or testing. “Bag 2 status” reads the time, weight and estimated hours from a clock-synced `bag.status` event when supplied. Missing estimates stay unknown. The CRM sends no equipment commands.
- **Dispatch** — Choose a released lot, buyer and due interval. Load queues the lot for that buyer. “Next order” reads the earliest pending load. Send uses the existing dispatch and notification service. Yard and Dispatch retain their existing site permissions.

All changes wait ten seconds before transmission. Undo cancels the pending action. Keep the page open until it reports success. If connectivity drops, refresh and verify before retrying. Chrome recognition can require internet. Use phone dictation or numeric entry, or take a display photo with the phone camera and attach it when back online. No offline write queue is installed. Shutter key delivery and Tamil voice availability depend on the phone. Check both on the intended device.

Run `node --test operator.test.mjs` on a Node version with TypeScript stripping and `python -m pytest` in the backend test environment.

Buyer matching remains planned for the operator view.

## Planned Analytics

Deferred until enough paired production and test data exist ([D-19](../docs/DECISIONS.md)); both run locally:

- **Batch-health check:** Flags dewatering or grading runs that behave unlike earlier good batches.
- **Strength forecast:** Estimates likely lot strength from batch and mix records, to plan testing. It never replaces the Release Gate test.

---

## Directory Layout

| Path | Part | Contents |
| :--- | :--- | :--- |
| `neon.ts` | **Active** | Declarative Neon PostgreSQL branch policy (DB only). |
| `schema/` | **Active** | Canonical PostgreSQL DDL (`001_initial_schema.sql`) with Quality Release Gate and hash-chain triggers. |
| `backend/` | **Active** | Production FastAPI (Python) API, Alembic migrations, RBAC, hash-chain verification, notifications, and `pytest` suite. |
| `frontend/` | **Active** | Production Next.js (App Router, TypeScript) CRM UI and public SSR QR Block Passport viewer. |
| `integrations/hub_sync/` | **Active** | Hub offline SQLite telemetry uploader and GSM SMS Outbox poller (`mineloop-sms` bridge). |

## Ask MineLoop

Set `GEMINI_API_KEY` (and `DEEPGRAM_API_KEY` for voice STT/TTS; optional `DEEPGRAM_STT_MODEL`, default `nova-3`, and `DEEPGRAM_TTS_MODEL`, default `aura-2-thalia-en`) in the backend environment or untracked backend `.env` and restart the API. Sign in with site access or super-admin access. Never expose keys through `NEXT_PUBLIC` variables. Gemini 3.1 Flash-Lite and Deepgram require internet access. Only the page label, voice audio, and recent conversation are sent on submission. Keep sensitive information out of chat. Clear chat removes local history. The assistant cannot act on equipment or records.
