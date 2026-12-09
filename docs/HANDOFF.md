# MineLoop — Team Handoff

[← Root README](../README.md) · [Decision Log](DECISIONS.md) · [Test Plan](TEST-PLAN.md) · [Glossary](GLOSSARY.md) · [Bench Wiring](../code/BENCH-WIRING.md)

---

## Purpose

This page tells a new team member (or an AI agent) where MineLoop stands, what is decided, what is still open, and what to work on next. Read it together with [`AGENTS.md`](../AGENTS.md), which holds the binding repository rules.

> **Patent caution:** A patent application for the core dewatering-and-grading method is being prepared. Until the faculty in-charge confirms it has been filed, do **not** add new design detail to this public repository: detection algorithms, calibration methods, control logic, or test data that explain *how* the method works. Discuss such material in private team channels first.

---

## Status at a Glance

| Area | State | Where |
| :--- | :--- | :--- |
| Concept & process architecture | Defined | [`README.md`](../README.md) |
| Decision log | Started (D-01 onward) | [`docs/DECISIONS.md`](DECISIONS.md) |
| Bench prototype wiring | Draft — assumptions to confirm | [`code/BENCH-WIRING.md`](../code/BENCH-WIRING.md) |
| Bench control programs (hub + 3 station boards) | Station 2 grader (manual grading mode) and Raspberry Pi hub step 1 written and tested in practice mode, **held outside the repo** under D-21 (team private drive). Mega and NodeMCU programs not written. | [`code/README.md`](../code/README.md) |
| GSM SMS utility | Available | [`code/send_sms.py`](../code/send_sms.py) |
| Custom CRM | Design spec only (tech stack not chosen) | [`crm/README.md`](../crm/README.md) |
| Component inventory | Updated with bench parts and geopolymer consumables | [`components/README.md`](../components/README.md) |
| Evidence & proofs | No `Verified` proofs yet; backlog listed | [`research/README.md`](../research/README.md) |
| Test plan | Draft | [`docs/TEST-PLAN.md`](TEST-PLAN.md) |
| Final reports | Not started | [`report/README.md`](../report/README.md) |

---

## What the Bench Prototype Is

The bench prototype proves the full loop at small scale using parts the team already has:

1. **Station 1 — Dewatering:** sludge is pumped from a pit vessel into a feed vessel, flocculated, and drained through a geotextile bag sitting on load cells.
2. **Station 2 — Grading:** filtrate passes an inline turbidity sensor; a servo-driven outlet routes it to Grade A, B or C collection.
3. **Station 3 — Blocks:** dewatered cake is mixed with quarry dust and a binder, pressed, cured with Grade B water and strength-tested.
4. **Control:** a Raspberry Pi hub coordinates three microcontroller boards, logs data, serves a local dashboard and sends SMS alerts. See [D-12](DECISIONS.md) for why the bench uses these boards instead of ESP32 nodes.

Sizes, dosages, thresholds and mix proportions are deliberately **not** recorded here (see [`AGENTS.md`](../AGENTS.md) scale policy). They belong in dated test records under [`research/`](../research/README.md).

---

## Open Decisions

| ID | Question | Owner | Notes |
| :--- | :--- | :--- | :--- |
| O-01 | Make the repository private until the patent filing is confirmed? | Team + faculty in-charge | Strongly recommended; see patent caution above. |
| O-02 | Target field controller: ESP32 nodes (current target) or keep the bench boards' split? | Hardware lead | Tracked in [D-12](DECISIONS.md). |
| O-03 | Exact model of the turbidity sensor used on the bench | Hardware lead | Needed for [`BENCH-WIRING.md`](../code/BENCH-WIRING.md) and calibration proof. |
| O-04 | Confirm Raspberry Pi model and that an Arduino Uno is available alongside the Mega | Hardware lead | Assumed in the wiring draft. |
| O-05 | Does the emergency stop have a spare contact for the software sense line? | Hardware lead | If not, jumper the sense input as described in the wiring draft. |
| O-06 | Block press type available (hydraulic / manual / compression machine) and how press force will be recorded | Materials lead | Affects the press inspection record in the CRM. |
| O-07 | CRM tech stack | Software lead | Spec is stack-agnostic until chosen. |

---

## Next Tasks

1. **Write the four bench programs** under `code/` — Raspberry Pi hub (Python), NodeMCU pit node, Mega Station 1, Uno Station 2 — following the fail-safe rules in [`AGENTS.md`](../AGENTS.md). *(Hold public push until O-01 is settled.)*
2. **Run the calibrations** in [`TEST-PLAN.md`](TEST-PLAN.md) (load cells, turbidity sensor) and register each as a `PRF-XXX` entry.
3. **Cast the binder trial cubes** for both product lines and log the results as proofs.
4. **Field visits** to M-sand washing plants to record real settling-pit practice (redact identities before committing — see [`research/README.md`](../research/README.md)).
5. **Choose the CRM stack** and start `crm/schema/`.

---

## How to Work in This Repo

- **GitHub first ([D-22](DECISIONS.md)):** this repository is the source of truth. Pull `main` before you start, commit every change to design, decisions or code in the same session, and update this page's status and next tasks before you stop. Chats and external docs are drafts.
- Branch from `main`, keep commits small, open a pull request for review. Do not push straight to `main`.
- Log every design choice in [`DECISIONS.md`](DECISIONS.md) with a new `D-XX` number; never renumber old entries.
- Put measured numbers only in `research/` with a `PRF-XXX` ID; reports cite those IDs.
- No phone numbers, SIM PINs, Wi-Fi passwords, quarry names or personal contacts in tracked files. Use `.env` (gitignored) and placeholders such as `+91XXXXXXXXXX`.
- Do not run `code/send_sms.py` or send serial commands to real hardware without the user's explicit go-ahead.
- After adding or moving Markdown files, check that relative links still resolve.
