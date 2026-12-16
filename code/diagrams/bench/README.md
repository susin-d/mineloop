# MineLoop — Bench Build Sheets and Diagrams

[← Code README](../../README.md) · [Bench Programs](../../bench/README.md) · [Bench Wiring](../../BENCH-WIRING.md) · [Handoff](../../../docs/HANDOFF.md)

---

Drawings for wiring the bench prototype on breadboards, made 2026-12-14, updated 2026-12-16 to show the laptop as the bench hub ([D-53](../../../docs/DECISIONS.md)). **Status: drawings only.** None of this wiring has been checked against the real parts yet; follow the labels printed on each module where they differ.

## Files

| File | What it shows |
| :--- | :--- |
| [`build_sheets.html`](build_sheets.html) | All sheets on one page, with a numbered plug list for every breadboard and a build order. Open it in a browser. |
| [`whole_system.png`](whole_system.png) | The whole bench: laptop hub and boards above; sludge bucket and pump → one-way valve → feed jar with level probe → geotube bag on a gravel tray over one load cell → IR sensor cup → servo outlet over jars A, B, C. |
| [`all_circuits.png`](all_circuits.png) | Every board, sensor and power source in one pin-to-pin circuit. |
| [`laptop_gsm_breadboard.png`](laptop_gsm_breadboard.png) | USB-serial adapter (plugged into the laptop) to the GSM module through the 1 kΩ / 2 kΩ divider; laptop USB to the Mega and Uno. |
| [`nodemcu_pit_node_breadboard.png`](nodemcu_pit_node_breadboard.png) | NodeMCU pit node (matches [`../../bench/pit_node/pit_node.ino`](../../bench/pit_node/pit_node.ino)). |
| [`esp32c6_pit_node_breadboard.png`](esp32c6_pit_node_breadboard.png) | ESP32-C6 Super Mini pit node: relay S on GPIO20, level probe on GPIO14, tactile STOP on GPIO3 (matches [`../../bench/pit_node_esp32c6/`](../../bench/pit_node_esp32c6/pit_node_esp32c6.ino)). |
| [`mega_station1_breadboard.png`](mega_station1_breadboard.png) | Mega + HX711 + one load cell, button, e-stop sense jumper, alarm LED. |
| [`uno_station2_breadboard.png`](uno_station2_breadboard.png) | Uno + servo on the 5 V power board + HW-201 IR sensor on D2 (second sensor on D3 later; matches [`../../bench/uno_station2/uno_ir_grader/`](../../bench/uno_station2/uno_ir_grader/uno_ir_grader.ino)). |
| [`src/`](src/) | Python scripts that draw the sheets. Run `python3 src/allsys.py` then `python3 src/page.py` from this folder to rebuild `build_sheets.html`. |

## Notes

- The relay drawn is the 3-pin **S / 5V / G** module with **COM / NO / NC** screws: 12 V + → COM, NO → pump +, NC left empty.
- The 12 V pump wiring stays on the relay screw terminals, never on a breadboard.
- Breadboard columns assume a common 30-column board whose rail holes skip every sixth position; on a different board keep the same rows and the nearest columns.
