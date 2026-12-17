# Mega — Station 1 dewatering

[← Code](../README.md) · [Bench wiring](../BENCH-WIRING.md) · [Hub](../hub/README.md)

[`mega_station1`](mega_station1/mega_station1.ino) runs on the Arduino Mega 2560 with a 2.4" MCUFRIEND TFT shield. It reads the HX711 load-cell bridge and shows the bag weight, fill bar and calibration status on the screen.

The shield plugs onto pins 2–9, A0–A4 and the power header, so the other parts use the 2×18 double header at the far end. Mega pins are numbered (22, 23, 24), with no D prefix.

| Pin | Use |
| --- | --- |
| 22 / 23 | HX711 DT / SCK |
| 5V / GND (double-header ends) | HX711 VCC / GND |
| 24 | Tare button (momentary, to GND) |

There is no E-stop sense input or alarm LED in this build. Serial is **9600 baud** with *Newline* line endings: `t` tares (tray empty) and `c<grams>` calibrates with a known weight, for example `c500`. The factor is saved in the Mega's EEPROM, so the screen shows grams after every tare and restart without re-uploading; `x` forgets it. A non-zero `calibrationFactor` in the code overrides the saved one. For debugging, `d` turns on one `[dbg]` line per reading (time, raw count, change from zero, grams, fill state, button, loop time), `s` prints a one-off status report (TFT ID, HX711 ready, offset, factor, tare count, free RAM) and `?` lists the commands. The hub ignores `[dbg]` lines. In the hub's USB monitor, assign this port to **Mega TFT**. Wiring diagram: [Station 1](../../docs/circuits/station1-mega-dewatering.svg).

```sh
arduino-cli compile --fqbn arduino:avr:mega:cpu=atmega2560 code/station1/mega_station1
```
