# AGENTS.md — MineLoop Repository Guide

This file provides authoritative project context, folder boundaries, evidence rules, and safety guardrails for AI coding, research, and documentation agents working in this repository.

---

## Project Summary

**MineLoop** is an on-site, closed-loop M-sand (manufactured sand) settling-pit sludge recycling system targeting M-sand washing plants across India and global quarrying hubs. It converts pit sludge into two traceable outputs:

1. **Graded Reusable Water:** Inline optical turbidity grading into **Grade A** (plant M-sand washing), **Grade B** (dust suppression and block curing), and **Grade C** (recirculated for re-filtration).
2. **Quality-Certified Paving & Building Blocks:** Dewatered mineral cake blended with quarry dust and a binder (OPC cement or geopolymer — two product lines), pressed, cured with recovered Grade B water, verified at a compression-strength **Quality Release Gate**, and dispatched with a **QR Block Passport**.

---

## Current Architecture (Source of Truth)

Always align new code, diagrams, and documentation with the current system architecture:

- **Main Edge Controller:** **Site hub, run on a laptop** ([D-53](docs/DECISIONS.md); the Raspberry Pi is no longer used) (process orchestration, local live dashboard, telemetry logging, CRM sync, and cellular **GSM SMS** alerts & buyer updates).
- **Backup & Field Controllers:** **ESP32** (redundant failover controller + distributed IoT station nodes for level shutoff, load-cell dewatering & flowless water volume accounting, inline optical turbidity sensing, fail-safe diverter, and E-stop monitoring).
- **Offline Communications:** Direct cellular **GSM SMS** via Neoway M590 serial modem (`mineloop-sms`, [`code/gsm`](code/gsm/README.md)) for remote quarry alerts and offline-capable buyer updates.
- **CRM & Traceability:** **Custom MineLoop CRM** (`crm/`, three parts: `frontend/` Next.js, `backend/` FastAPI + Postgres, `iot/` hub agent on the hub laptop — D-31, D-35) with QR Block Passports, Quality Release Gating (`Pressed → Curing → PendingTest → Released / Held → Dispatched`), and **SMS + WhatsApp** buyer notifications.
- **Bench Prototype:** Laptop hub + NodeMCU or ESP32-C6 pit node + Arduino Mega (Station 1) + Arduino Uno (Station 2), using parts in hand. Documented as a draft in `code/BENCH-WIRING.md`; ESP32 remains the field target (see `docs/DECISIONS.md`, D-12).
- **Scale Policy:** Keep documentation **scale-agnostic** until plant/batch sizing is formally finalized and verified.

### Deprecated Details — Do NOT Reintroduce

Unless explicitly requested by the user with verified updates, **never** reintroduce outdated details from earlier prototype drafts:
- Competition IDs, stage labels, prototype budgets, or old demo URLs in external docs.
- Unfinalized scale numbers, batch weights, NTU thresholds, block mix ratios, block dimensions, or unverified rupee/dollar ROI estimates.
- Superseded stack items (`Google Sheets`, `Google Apps Script`, `AppSheet`, or single-ESP32-only control).
- Raspberry Pi as the hub (dropped in D-53; the hub runs on a laptop).

---

## Repository Structure & Folder Rules

| Path | Role | Agent Guidelines |
| :--- | :--- | :--- |
| `README.md` | External pitch & stakeholder overview | Keep concise, scale-agnostic, and free of low-level pinout tables or unverified figures. |
| `docs/` | Team handoff, decision log (`D-XX`), test plan, glossary | Read `docs/HANDOFF.md` first. Log every design choice in `docs/DECISIONS.md`; never renumber entries. No measured numbers here — those go in `research/`. |
| `code/` | IoT edge hub, ESP32 firmware, bench prototype wiring & comms utilities (`code/README.md`, `code/BENCH-WIRING.md`) | Document CLI/setup clearly; keep site hub + ESP32 roles consistent; preserve fail-safe defaults. |
| `crm/` | Custom MineLoop CRM: `frontend/`, `backend/`, `iot/` (`crm/README.md`, `crm/iot/README.md`) | Keep the three parts separate (D-35); change the hub event contract in `crm/iot/contract/` first; never add a CRM path that commands site hardware (D-27); enforce `Released`-only order dispatch. |
| `research/` | Research rules, verified stats, lab logs & field proofs (`research/README.md`) | Separate `Verified`, `In Progress`, and `Provisional` entries; assign sequential `PRF-XXX` Proof IDs. |
| `report/` | Final stakeholder & technical reports (`report/README.md`) | Every quantitative claim, lab result, or economic metric must cite a `Verified` `PRF-XXX` link in `../research/`. |

---

## Key Working Rules

### 0. Source of Truth — GitHub First
- **This repository is the single source of truth.** `github.com/susin-d/mineloop` (branch `main`) holds the authoritative design, decisions, components, wiring, test plan, code and evidence. Chat transcripts, Claude Docs, drive files and slides are working drafts: when they disagree with this repository, the repository wins.
- **Update as you go.** Any session (human or AI) that changes a decision, design, component, wiring, test, CRM spec or program must commit that change here in the same session, directly on `main` ([D-60](docs/DECISIONS.md)). A change that exists only in a chat, an attachment or an external doc is not done.
- **Code lives here.** Every program that runs on the hub or a station board goes under `code/`, in its part's folder (`code/hub`, `code/station1` Mega, `code/station2` Uno, `code/station3` NodeMCU pit node, `code/gsm`; [D-61](docs/DECISIONS.md), [D-63](docs/DECISIONS.md)), with setup notes in that folder's README.
- **Start and finish with the repo.** Begin each session by pulling `main` and reading this file and `docs/HANDOFF.md`; end it by updating the status and next tasks in `docs/HANDOFF.md`.
- **Exceptions are held, not lost.** Material barred by section 3 (privacy) stays in the team's private drive; record in `docs/HANDOFF.md` only that it exists and where, never its content. Move it in once the restriction is lifted (for example, after the patent filing is confirmed or the repository is made private).
- **External copies point back here.** Drafts that reuse repository content state "Source: github.com/susin-d/mineloop" and are refreshed from the repository, never the other way round.

### 1. Evidence & Documentation Integrity
- **Zero fabricated numbers:** Never invent test results, water yields, strength measurements, turbidity cutoffs, or cost figures.
- **Claim-to-proof traceability:** In `report/`, link every factual claim to a `Verified` entry in `research/README.md` (and its raw artifact file once present).
- **Link integrity:** When adding or moving Markdown files, verify that all relative links and heading anchors across READMEs still resolve cleanly.

### 2. IoT Safety & Hardware Guardrails
- **Fail-safe default:** Any optical sensor fault, disconnection, frozen telemetry, timeout, or emergency stop must force water routing to **Grade C** recirculation, halt sludge feed pumping, and require manual operator reset.
- **No unsolicited hardware commands:** Never execute live SMS transmissions (`mineloop-sms send`) or serial commands against physical modems/controllers without explicit user confirmation.
- **SMS tool:** `mineloop-sms` ([`code/gsm`](code/gsm/README.md), Rust) enforces the GSM 03.38 160-septet single-part SMS limit. `mineloop-sms status` sends AT queries to the modem, so it also needs the go-ahead on real hardware.

### 3. Privacy & Security
- **No secrets or personal identifiers:** Never place real phone numbers, SIM PINs, Wi-Fi passwords, API keys, or unredacted quarry identities into documentation, examples, or new source files. Use placeholders (e.g., `+91XXXXXXXXXX`) in docs and environment variables/untracked config in code.
- **Respect existing code scope:** Do not modify existing code files (such as `code/gsm`) unless explicitly requested.

### 4. Decisions & Patent Caution
- **Decision log:** Record each architecture, process or product decision as a new `D-XX` entry in `docs/DECISIONS.md`; supersede rather than edit old entries.
- **Patent caution:** A patent application for the core method is being prepared. The repository is **private** ([D-23](docs/DECISIONS.md)), so all code, algorithms, calibration methods and test data are committed here. Do **not** make the repository public, fork it publicly, or copy method details to public sites until the faculty in-charge confirms the patent has been filed.

### 5. Git Hygiene
- Edit and commit directly on `main` and push `main` ([D-60](docs/DECISIONS.md)). Pull first so the push is a fast-forward. Use a branch and pull request only when asked.
- Keep commits small, descriptive, and logically grouped.
- Do not commit secrets, `.env` files, virtual environments (`.venv/`), caches (`__pycache__/`), or temporary scratch files.
