# MineLoop Research — Rules, Statistics & Proofs

[← Root README](../README.md) · [IoT Code](../code/README.md) · [CRM Design](../crm/README.md) · [Final Reports](../report/README.md)

---

## Purpose

This directory is the **single source of truth for evidence** behind MineLoop. Every statistic, laboratory measurement, sensor calibration curve, economic claim, and field observation referenced in [Final Reports](../report/README.md) must trace back to a documented artifact stored or cited here.

---

## Research & Evidence Rules

1. **Primary & Traceable Sources Only**
   - Every statistic or measurement must record its **source/organization**, **date**, **collection or test methodology**, and a direct link to the **raw artifact** (lab certificate, CSV log, datasheet, government/industry publication, or dated field note).
2. **Strict Status Separation (`Verified` vs. `In Progress` vs. `Provisional`)**
   - **`Verified`:** Backed by a primary external publication, signed laboratory report, or reproducible logged measurement stored in this folder. Eligible for citation in final reports.
   - **`In Progress`:** Active test series or data collection currently underway. Must not be presented as final results.
   - **`Provisional`:** Unverified working assumption or literature estimate awaiting site/lab confirmation. **Never** cite as proven fact in stakeholder reports.
3. **Reproducibility & Raw Data Preservation**
   - Laboratory and sensor-calibration proofs must preserve raw data alongside summaries (instrument reference used, sample size/replicates, environmental conditions, and calculation formulas).
   - Keep raw records unmodified; log derived calculations or analyses in separate summary files.
4. **Scale-Agnostic Honesty**
   - Do not extrapolate unvalidated bench numbers to commercial plant capacity without an explicit, documented scaling model marked with its assumptions.
5. **Privacy & Redaction**
   - Strip personal phone numbers, unconsented personal names, and confidential quarry identifiers before committing field notes, photos, or spreadsheets.

---

## Proof Tracks (Planned Organization)

As research artifacts are finalized, organize them under four dedicated tracks:

| Track Folder | Status | Scope & Expected Artifacts |
| :--- | :--- | :--- |
| `market-stats/` | *(Planned)* | M-sand production statistics, settling-pit sludge generation rates, JCB/tipper hauling benchmarks, water usage data, and regulatory/environmental references. |
| `lab-material/` | *(Planned)* | Flocculation jar-test records, dewatering & oven-dry cake moisture logs, block formulation trials, and accredited compression-strength test certificates. |
| `calibration-iot/` | *(Planned)* | Inline dual-angle IR turbidity calibration curves vs. laboratory turbidimeters, load-cell calibration logs, flowless volume accounting checks, and fail-safe response logs. |
| `field-evidence/` | *(Planned)* | M-sand quarry site observations, settling-pit waste surveys, process photos, and on-site operational notes. |

---

## Master Proof Index

Every finalized proof receives a sequential **Proof ID** (`PRF-001`, `PRF-002`, …). Documents inside [`report/`](../report/README.md) cite these exact IDs so reviewers can audit any claim in one click.

| Proof ID | Track | Claim / Metric Supported | Artifact / Source Path | Status |
| :--- | :--- | :--- | :--- | :--- |
| `PRF-001` | Market Stats | *(Template row — replace when first verified market/hauling stat is added)* | `market-stats/` *(Planned)* | `Pending` |
| `PRF-002` | Lab & Material | *(Template row — replace when flocculation/dewatering or strength certificate is added)* | `lab-material/` *(Planned)* | `Pending` |
| `PRF-003` | Calibration & IoT | *(Template row — replace when optical turbidity / load-cell calibration log is added)* | `calibration-iot/` *(Planned)* | `Pending` |
| `PRF-004` | Field Evidence | *(Template row — replace when quarry field survey or site proof is added)* | `field-evidence/` *(Planned)* | `Pending` |

---

## Planned Proof Backlog

Expected proofs from the bench test plan ([`docs/TEST-PLAN.md`](../docs/TEST-PLAN.md)). Each becomes a `PRF-XXX` entry once its raw data exist.

| Planned evidence | Test | Track |
| :--- | :--- | :--- |
| Load-cell calibration log | T-01 | `calibration-iot/` |
| Turbidity sensor vs laboratory turbidimeter | T-02 | `calibration-iot/` |
| Grade switching and fail-safe response logs | T-03, T-04 | `calibration-iot/` |
| Per-grade water accounting check | T-05 | `calibration-iot/` |
| Flocculant jar test | T-06 | `lab-material/` |
| Dewatering curve and oven-dry cake moisture | T-07 | `lab-material/` |
| Binder trial cube strengths (cement and geopolymer lines) | T-08 | `lab-material/` |
| Block strength per IS method and product class | T-09 | `lab-material/` |
| M-sand washing-plant settling-pit observations (identities redacted) | Field visits | `field-evidence/` |
| Emission factors for cement, fly ash, GGBS and activator (for CO₂ per block) | Literature | `market-stats/` |

---

## How to Add a New Proof

1. **Place the raw artifact** (PDF, CSV, Markdown note, or image) inside the matching track directory (`market-stats/`, `lab-material/`, `calibration-iot/`, or `field-evidence/`).
2. **Include a metadata header** (or companion `.md` note) stating source/lab, date, test method or citation, and key takeaway.
3. **Register the entry** in the [Master Proof Index](#master-proof-index) with the next sequential `PRF-XXX` ID and its honest verification status (`Verified`, `In Progress`, or `Provisional`).
4. **Link from reports** using the relative citation convention defined in [`report/README.md`](../report/README.md).
