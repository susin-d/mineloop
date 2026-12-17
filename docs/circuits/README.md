# Station circuit diagrams

[← Handoff](../HANDOFF.md) · [Bench wiring](../../code/BENCH-WIRING.md) · [System design](../SYSTEM-DESIGN.md)

One SVG per station of the bench prototype. Pins come from the sketches under `code/`; text tables are in [`BENCH-WIRING.md`](../../code/BENCH-WIRING.md). **Draft:** confirm every connection on the real parts before power-up.

| Diagram | Board and sketch |
| --- | --- |
| [Station 1 — dewatering weight](station1-mega-dewatering.svg) | Arduino Mega 2560 + TFT shield, HX711, one 4-wire load cell, tare button · [`mega_station1`](../../code/station1/mega_station1/mega_station1.ino) |
| [Station 2 — grading outlet](station2-uno-grading.svg) | Arduino Uno, turbidity sensor, SG90 servo, 5 V relay and 12 V filtrate pump through the shared E-stop · [`uno_grader`](../../code/station2/uno_grader/uno_grader.ino) |
| [Station 3 — pit feed pump](station3-pit-node.svg) | NodeMCU relay and level probe, 12 V feed pump through the shared E-stop, plus the Uno backup · [`pit_node`](../../code/station3/pit_node/pit_node.ino), [`uno_pit`](../../code/station3/uno_pit/uno_pit.ino) |
| [Hub and GSM links](hub-gsm-links.svg) | Laptop USB/Wi-Fi links to the stations, USB-serial adapter → Neoway M590E with the RX divider |

The whole system on one sheet is [`mineloop-circuit-and-system-design.svg`](../mineloop-circuit-and-system-design.svg). Its station circuits (Layer 2) are drawn with realistic part models by [`gen_overall_layer2.py`](gen_overall_layer2.py); run `python docs/circuits/gen_overall_layer2.py docs/mineloop-circuit-and-system-design.svg` after editing it. That sheet's Station 1 follows the control-firmware pins (D2/D3/D4/D5/D8).

**Open point:** the committed Mega sketch is the TFT build (HX711 on D22/D23, tare button on D24, shield on D2–D9 and A0–A4). `BENCH-WIRING.md` still lists the control-firmware pins (D2/D3/D4/D5/D8), which clash with the shield. The Station 1 diagram follows the sketch and flags this.

To change a diagram, edit [`gen_circuits.py`](gen_circuits.py) and run it from the repository root:

```sh
python docs/circuits/gen_circuits.py docs/circuits
```
