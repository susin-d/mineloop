# MineLoop Final Reports

[← Root README](../README.md) · [Research & Proofs](../research/README.md) · [IoT Code](../code/README.md) · [CRM Design](../crm/README.md)

---

## Purpose

This directory contains finalized external, technical, and impact reports for **MineLoop**. Unlike exploratory notes or working assumptions, every quantitative claim, laboratory result, performance figure, and economic statement published here must link directly to verified evidence in [`research/`](../research/README.md).

---

## Final Report Index

Documents will be listed here as they move from planning through review to publication:

| Report | Audience | Primary Proof Sources | Status |
| :--- | :--- | :--- | :--- |
| Executive Stakeholder & Pitch Report | Quarry operators, partners, external reviewers | `market-stats/`, `field-evidence/` | `Planned` |
| End-to-End Technical & Validation Report | Engineers, lab reviewers, technical partners | `lab-material/`, `calibration-iot/` | `Planned` |
| Economics & Circularity Impact Brief | Commercial stakeholders, ESG/compliance reviewers | `market-stats/`, `lab-material/` | `Planned` |

*(Update this table with exact relative file links, version numbers, and publication dates as each report enters `Draft` or `Final`.)*

---

## Claim-to-Proof Linking Rules

To keep every final report auditable and free of unsupported claims:

1. **Cite by Proof ID (`PRF-XXX`) with a Direct Relative Link**
   - Every numerical statistic, lab measurement, or benchmark must reference its corresponding entry in the [Master Proof Index](../research/README.md#master-proof-index) and, once archived, the specific evidence file under `../research/`.
   - Standard inline Markdown pattern:
     ```markdown
     Claim statement supported by verified measurement ([PRF-001](../research/README.md#master-proof-index)).
     ```
2. **Only Cite `Verified` Proofs as Fact**
   - Entries marked `Provisional`, `In Progress`, or `Pending` in [`research/README.md`](../research/README.md) must either be omitted from final reports or explicitly labeled as unverified working targets.
3. **Preserve Architecture Consistency**
   - Ensure system descriptions stay aligned with the root overview ([`README.md`](../README.md)): scale-agnostic until finalized, **site hub** (a laptop today) + **ESP32** backup & distributed IoT nodes, **GSM SMS** offline alerts, and the **Custom MineLoop CRM** (`crm/`).

---

## Pre-Publish Verification Checklist

Before marking any report as `Final`:

- [ ] Every quantitative figure, lab test result, and market statistic links to a `Verified` `PRF-XXX` record in [`../research/README.md`](../research/README.md).
- [ ] All relative links to `../research/`, `../code/`, and `../crm/` resolve with zero broken paths.
- [ ] No superseded prototype specs, unfinalized scale numbers, or deprecated tools appear anywhere in the document.
- [ ] No personal phone numbers, credentials, or unredacted third-party quarry identifiers are exposed.
- [ ] The report entry in the [Final Report Index](#final-report-index) is updated with its version, date, and `Final` status.
