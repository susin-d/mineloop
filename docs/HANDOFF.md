# MineLoop — Team Handoff

[← Root README](../README.md) · [System Design](SYSTEM-DESIGN.md) · [Decision Log](DECISIONS.md) · [Test Plan](TEST-PLAN.md) · [Glossary](GLOSSARY.md) · [Bench Wiring](../code/BENCH-WIRING.md)

---

## Purpose

This page tells a new team member (or an AI agent) where MineLoop stands, what is decided, what is still open, and what to work on next. Read it together with [`AGENTS.md`](../AGENTS.md), which holds the binding repository rules.

> **Patent caution:** A patent application for the core dewatering-and-grading method is being prepared. The repository is **private** ([D-23](DECISIONS.md)), so all code and test data belong here. Do not make it public, or share method details publicly, until the faculty in-charge confirms the patent has been filed.

---

## Status at a Glance

| Area | State | Where |
| :--- | :--- | :--- |
| Concept & process architecture | Defined | [`README.md`](../README.md) |
| Whole-system design (stations, controllers, hub, CRM integration, messages, fail-safes) | Draft, 2026-12-11 | [`docs/SYSTEM-DESIGN.md`](SYSTEM-DESIGN.md) |
| Decision log | Started (D-01 onward) | [`docs/DECISIONS.md`](DECISIONS.md) |
| Bench prototype wiring | Draft — assumptions to confirm | [`code/BENCH-WIRING.md`](../code/BENCH-WIRING.md) |
| Bench control programs (hub + 3 station boards) | Station 2 grader in manual grading mode ([D-24](DECISIONS.md)), laptop dashboard and Raspberry Pi hub step 1 **committed** and tested in practice mode only; grade limits kept in local config ([D-25](DECISIONS.md)). NodeMCU pit node and its hub panel written 2026-12-11 ([D-29](DECISIONS.md)), not yet run on hardware. Mega program not written. | [`code/bench/README.md`](../code/bench/README.md) |
| GSM SMS utility | Available | [`code/send_sms.py`](../code/send_sms.py) |
| Custom CRM | Built in three parts ([D-35](DECISIONS.md)): **frontend** (Next.js, incl. read-only Site hubs page), **backend** (FastAPI + Postgres, event ingest and SMS jobs, [D-36](DECISIONS.md)) and **IoT** hub agent for the Pi (outbox, sync, SMS jobs, device registry, [D-37](DECISIONS.md)). All tested locally, incl. hub step 1 → agent → backend end to end; nothing deployed or run on the Pi yet. Stack [D-31](DECISIONS.md)–[D-34](DECISIONS.md). UI refreshed to the team's reference design ([D-38](DECISIONS.md)). | [`crm/README.md`](../crm/README.md), [`crm/iot/README.md`](../crm/iot/README.md) |
| Component inventory | Updated with bench parts and geopolymer consumables | [`components/README.md`](../components/README.md) |
| Evidence & proofs | No `Verified` proofs yet; backlog listed | [`research/README.md`](../research/README.md) |
| Test plan | Draft | [`docs/TEST-PLAN.md`](TEST-PLAN.md) |
| Final reports | Not started | [`report/README.md`](../report/README.md) |

---

## What the Bench Prototype Is

The bench prototype proves the full loop at small scale using parts the team already has:

1. **Station 1 — Dewatering:** sludge is pumped from a pit vessel into a feed vessel, flocculated, and drained through a geotextile bag sitting on load cells.
2. **Station 2 — Grading:** filtrate is graded for turbidity and a servo-driven outlet routes it to Grade A, B or C collection. Until a sensor is available the operator reads a lab nephelometer and enters the value (manual grading mode, [D-24](DECISIONS.md)).
3. **Station 3 — Blocks:** dewatered cake is mixed with quarry dust and a binder, pressed, cured with Grade B water and strength-tested.
4. **Control:** a Raspberry Pi hub coordinates three microcontroller boards, logs data, serves a local dashboard and sends SMS alerts. See [D-12](DECISIONS.md) for why the bench uses these boards instead of ESP32 nodes.

Sizes, dosages, thresholds and mix proportions are deliberately **not** recorded here (see [`AGENTS.md`](../AGENTS.md) scale policy). They belong in dated test records under [`research/`](../research/README.md).

---

## Open Decisions

| ID | Question | Owner | Notes |
| :--- | :--- | :--- | :--- |
| O-01 | ~~Make the repository private until the patent filing is confirmed?~~ | Team + faculty in-charge | **Resolved 2026-12-09:** repository made private ([D-23](DECISIONS.md)). |
| O-02 | Target field controller: ESP32 nodes (current target) or keep the bench boards' split? | Hardware lead | Tracked in [D-12](DECISIONS.md). |
| O-03 | Exact model of the turbidity sensor used on the bench | Hardware lead | Needed for [`BENCH-WIRING.md`](../code/BENCH-WIRING.md) and calibration proof. |
| O-04 | Confirm Raspberry Pi model and that an Arduino Uno is available alongside the Mega | Hardware lead | Assumed in the wiring draft. |
| O-05 | Does the emergency stop have a spare contact for the software sense line? | Hardware lead | If not, jumper the sense input as described in the wiring draft. |
| O-06 | Block press type available (hydraulic / manual / compression machine) and how press force will be recorded | Materials lead | Affects the press inspection record in the CRM. |
| O-07 | ~~CRM tech stack~~ | Software lead | **Resolved 2026-12-10:** Next.js + FastAPI + Neon Postgres ([D-31](DECISIONS.md)). |
| O-08 | Where to host the CRM backend and frontend, and who holds the Neon and storage accounts | Software lead | Needed before buyers can scan passports; keys and URLs go in `.env`, never in the repo. |

---

## Next Tasks

1. **Build and test the pit node** (TEST mode, then HUB mode) following [`code/bench/README.md`](../code/bench/README.md#build-the-pit-node-nodemcu); record the level-stop and watchdog checks (T-04).
2. **Bring up hub step 1 on the real Pi and Uno** ([`code/bench/README.md`](../code/bench/README.md)): set local grade limits, run the quick test and the fail-safe test, and record them (T-03, T-04).
3. **Write the Station 1 (Mega) program** using the message format in [System Design §5.2](SYSTEM-DESIGN.md#52-hub--station-1-mega--planned); confirm or revise the Mega part of [D-28](DECISIONS.md).
4. **Hub step 2:** batch state machine, weight-based water accounting, SQLite event outbox and SMS alerts ([System Design §6–10](SYSTEM-DESIGN.md#6-batch-lifecycle-on-the-hub)).
5. **Run the calibrations** in [`TEST-PLAN.md`](TEST-PLAN.md) (load cells; turbidity sensor once one is available) and register each as a `PRF-XXX` entry. Record the jar-test and grading results the team already ran.
6. **Cast and test the binder trial cubes** for both product lines and log the results as proofs.
7. **Bring up the CRM IoT link on the bench** ([`crm/iot/README.md`](../crm/iot/README.md#set-it-up-on-the-pi-bench)): run the backend (laptop or hosted, O-08), mint a hub key, fill `crm/iot/config/hub.env`, run `python3 -m hub_agent doctor`, then `once`, then install the service. Keep `MINELOOP_SMS_LIVE=false` until the team agrees to a live SMS test.
8. **Hub step 2 writes events to the outbox directly** (`water.credited`, `batch.*`, `weight.sample`) with `hub_agent.outbox.Outbox`, then set `MINELOOP_STEP1_ADAPTER=false`. Match Uno `OUTLET` replies by command order (step 1 leaves the first of two same-second entries unconfirmed).
9. **Review and merge the CRM pull requests** (#7, then the UI refresh on top of it, [D-38](DECISIONS.md)); after that the old `feat/crm-production` branch can be deleted (its work is carried over, decisions renumbered D-31–D-34).
10. **Field visits** to M-sand washing plants (redact identities before committing — see [`research/README.md`](../research/README.md)).

---

## How to Work in This Repo

- **GitHub first ([D-22](DECISIONS.md)):** this repository is the source of truth. Pull `main` before you start, commit every change to design, decisions or code in the same session, and update this page's status and next tasks before you stop. Chats and external docs are drafts.
- Branch from `main`, keep commits small, open a pull request for review. Do not push straight to `main`.
- Log every design choice in [`DECISIONS.md`](DECISIONS.md) with a new `D-XX` number; never renumber old entries.
- Put measured numbers only in `research/` with a `PRF-XXX` ID; reports cite those IDs.
- No phone numbers, SIM PINs, Wi-Fi passwords, quarry names or personal contacts in tracked files. Use `.env` (gitignored) and placeholders such as `+91XXXXXXXXXX`.
- Do not run `code/send_sms.py` or send serial commands to real hardware without the user's explicit go-ahead.
- After adding or moving Markdown files, check that relative links still resolve.
