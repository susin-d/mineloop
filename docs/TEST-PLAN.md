# MineLoop — Bench Test Plan (Draft)

[← Handoff](HANDOFF.md) · [Research & Proofs](../research/README.md) · [Bench Wiring](../code/BENCH-WIRING.md)

---

## Rules for Every Test

- **Set the pass criterion before the test** and write it in the test record. Do not change it after seeing results.
- **Record raw data** (CSV or photos of instrument displays) plus date, instrument used, sample count and conditions.
- **Register the result** in the [Master Proof Index](../research/README.md#master-proof-index) with the next `PRF-XXX` ID and an honest status.
- **No numbers in this file.** Thresholds and results live in the dated test records under `research/`.
- Safety tests that involve the pump or mains power need two people present and the emergency stop within reach.

---

## Test List

| ID | Test | What it shows | Method (summary) | Proof track |
| :--- | :--- | :--- | :--- | :--- |
| T-01 | Load-cell calibration | Weight readings are accurate across the working range | Tare, then load known masses up and down the range; record readings and fit. | `calibration-iot/` |
| T-02 | Turbidity sensor calibration | Sensor output maps reliably to laboratory turbidity | Measure a set of prepared water samples with both the bench sensor and a lab turbidimeter; fit and record error. | `calibration-iot/` |
| T-03 | Grade switching | Outlet moves to the correct grade and does not chatter near a boundary | Feed samples on either side of each grade boundary; log grade changes and timing. | `calibration-iot/` |
| T-04 | Fail-safe response | System goes to Grade C and stops the pump on every fault | Unplug the sensor, stop the hub, press the emergency stop, trigger the level probe, force a timeout. Record response time and state each time. | `calibration-iot/` |
| T-05 | Water accounting check | Litres credited per grade match what was collected | Compare the hub's per-grade totals with the weighed contents of each collection jar. | `calibration-iot/` |
| T-06 | Flocculant jar test | Dose that gives fast settling and clear filtrate for this sludge | Standard jar test across a dose series; record settling and clarity. | `lab-material/` |
| T-07 | Dewatering and cake moisture | How long the bag takes to reach pressable cake | Log bag weight over time; check moisture of cake samples by oven-drying. | `lab-material/` |
| T-08 | Binder trial cubes | Strength of each binder option | Cast cubes for each trial mix of both product lines; test compression strength at the planned ages. | `lab-material/` |
| T-09 | Block strength and class | Which product class a lot qualifies for | Test pressed blocks per the relevant IS method; assign class per [D-11](DECISIONS.md). | `lab-material/` |
| T-10 | SMS alert path | Alerts reach the operator offline | Send a test SMS from the hub **only with explicit user approval**; log delivery. | `calibration-iot/` |
| T-11 | CRM release gate | Untested or failed lots cannot be dispatched | Try to add `Held` and `PendingTest` lots to an order; confirm they are refused. | (software test log) |
