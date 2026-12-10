# MineLoop — Decision Log

[← Handoff](HANDOFF.md) · [Root README](../README.md)

---

Each decision gets the next `D-XX` number and is never renumbered. To change a decision, add a new entry that supersedes the old one and mark the old one `Superseded by D-YY`.

**Status values:** `Accepted` (in force) · `Open` (being decided) · `Superseded`.

| ID | Date | Decision | Why | Status |
| :--- | :--- | :--- | :--- | :--- |
| D-01 | 2026-11 | Target the settling pits of **M-sand washing plants**, where fine sludge accumulates and is dug out and hauled away. | That is where the sludge and the disposal cost actually sit. | Accepted |
| D-02 | 2026-11 | Produce **two outputs**: graded reusable water (Grade A / B / C) and building blocks from the dewatered cake. | Recovers both the water and the mineral fines instead of dumping them. | Accepted |
| D-03 | 2026-11 | **Fail-safe to Grade C**: on startup, sensor fault, frozen telemetry, timeout or emergency stop, route water to Grade C, stop the feed pump and require a manual operator reset. | Turbid water must never reach clean reuse storage. | Accepted |
| D-04 | 2026-11 | Account for recovered water **by load-cell weight loss**, not mechanical flow meters. A turbine flow sensor was considered and dropped. | Flow meters clog and drift in fine mineral slurry. | Accepted |
| D-05 | 2026-11 | Dewater with **anionic PAM flocculant** and a **geotextile bag** on a drainage bed, with dose tuned by site jar testing. | Low-cost, gravity-driven and proven in practice. | Accepted |
| D-06 | 2026-12 | **Raspberry Pi** is the main hub (orchestration, dashboard, logging, CRM sync, SMS). | Enough compute for dashboard and logging; runs offline. | Accepted |
| D-07 | 2026-12 | **Offline SMS** through a Neoway M590 GSM modem driven by [`code/send_sms.py`](../code/send_sms.py). The modem is 2G-only, so it needs a SIM on an operator that still runs 2G in the area. Power it from its own supply, never from the Pi. | Quarries often have weak or no internet. | Accepted |
| D-08 | 2026-12 | Build a **custom MineLoop CRM**. Google Sheets, Apps Script and AppSheet are superseded. | Need release gating, passports and offline-first sync that sheet tools do not enforce. | Accepted |
| D-09 | 2026-12 | **Quality Release Gate**: blocks can be dispatched only after a recorded compression-strength pass (`Released`); failures stay `Held` and traceable. | Buyers must never receive untested or failed blocks. | Accepted |
| D-10 | 2026-12 | **Two binder product lines**: cement-based and geopolymer (fly ash and/or GGBS with an alkaline activator). Proportions are set by trial, recorded as proofs. | Geopolymer can cut cement use and carbon; needs side-by-side evidence. | Accepted |
| D-11 | 2026-12 | **Product class is assigned by test result**, not in advance: landscaping block, masonry block (IS 2185-1) or paver (IS 15658), depending on the strength each lot achieves. | Lets one process serve several markets honestly. | Accepted |
| D-12 | 2026-12 | **Bench prototype** uses boards in hand: Raspberry Pi hub + NodeMCU (pit node) + Arduino Mega (Station 1) + Arduino Uno (Station 2). ESP32 nodes remain the field target. | No extra purchase for the bench; same hub-and-node pattern. Whether the field version keeps ESP32 is open (O-02). | Open |
| D-13 | 2026-12 | Bench water grading uses an **available analog turbidity sensor**, calibrated against a laboratory turbidimeter. The final field sensor design is open. | Uses equipment already available; calibration makes readings traceable. | Accepted (bench) |
| D-14 | 2026-12 | Bench feed uses a **DC submersible pump**; gravity feed is the fallback if it cannot handle the sludge. | Simple and cheap; fallback avoids blocking the demo. | Accepted |
| D-15 | 2026-12 | **Every node goes safe on its own** if the hub falls silent beyond a configurable watchdog timeout. The emergency stop is **hard-wired** in the pump power line, independent of software. | Safety cannot depend on one computer or on code running. | Accepted |
| D-16 | 2026-12 | **Scale-agnostic documentation**: no plant or batch sizes, thresholds, mix ratios, dimensions or cost figures until verified. | Prevents unverified numbers spreading into reports. | Accepted |
| D-17 | 2026-12 | **QR Block Passport** per lot, with a lot code, delivery code and hashed stage records so tampering is detectable. | Buyers and auditors can check provenance without logging in. | Accepted |
| D-18 | 2026-12 | Show **estimated CO₂ per block** on the passport using cited emission factors. Carbon-credit participation only when volumes are pooled across sites. | Single sites are too small for credits; the per-block figure is still useful to buyers. | Accepted (provisional factors) |
| D-19 | 2026-12 | **AI features are deferred** until enough paired data exist: a batch-health anomaly check and a block-strength forecast, both running locally. | Models trained on a handful of batches would be misleading. | Accepted |
| D-20 | 2026-12 | Operator interface is **voice-first and photo-backed** (speak entries, photograph instrument displays as proof). Voice input needs internet in common browsers, so typed entry stays available. | Many operators work with gloves and dust; photos add evidence. | Accepted |
| D-21 | 2026-12 | Hold new design detail out of this public repository until the patent filing is confirmed (see [Handoff](HANDOFF.md)). | Public disclosure before filing can block a patent. | Accepted |
| D-22 | 2026-12 | **CRM tech stack**: Next.js (App Router, TypeScript) + Tailwind CSS frontend, FastAPI (Python) backend (native PBKDF2 + `HttpOnly` JWT auth), **Neon (PostgreSQL database only)** in `aws-ap-southeast-1`, and S3-compatible bucket for evidence uploads. | Fast SSR for public QR Passports, Python alignment with the Pi hub and `send_sms.py`, branchable Postgres on Neon without auth/storage vendor lock-in. | Accepted |
| D-23 | 2026-12 | **Cloud-hosted CRM + Raspberry Pi offline sync queue**: Pi buffers telemetry locally in SQLite and polls a CRM SMS Outbox when online. | Buyers can scan QR Block Passports anytime while remote quarries keep operating through internet outages. | Accepted |
| D-24 | 2026-12 | **Multi-site CRM tenancy** from v1 (`sites`, site-scoped RBAC for Operator / QA / Dispatch / OrgAdmin, per-site Pi API keys). | Matches the `ML-SITE-YYMMDD-NN-C` lot code format and avoids a costly single-to-multi-site rewrite. | Accepted |
| D-25 | 2026-12 | **Hybrid buyer notifications**: Meta WhatsApp Cloud API (with a `wa.me` click-to-chat fallback flag) when online, plus GSM SMS routed through the Pi's Neoway M590 modem (`send_sms.py`) via the CRM SMS Outbox. | Enables immediate zero-approval launch via `wa.me` and offline cellular fallback via the existing GSM modem. | Accepted |
