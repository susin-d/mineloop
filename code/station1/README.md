# Mega — Station 1 dewatering

[← Code](../README.md) · [Bench wiring](../BENCH-WIRING.md) · [Hub](../hub/README.md)

[`mega_station1`](mega_station1/mega_station1.ino) runs on the Arduino Mega 2560. It reads the HX711 load-cell bridge, the normally-closed E-stop sense and the D4 reset button. It has no software actuator command.

| Pin | Use |
| --- | --- |
| D2 / D3 | HX711 DATA / CLOCK |
| D4 | Reset button (momentary, to GND) |
| D5 | E-stop sense (NC, opens on trip or wire break) |
| D8 | Alarm LED |

Serial at **115200 baud**. Every 250 ms it sends `<seq>,<raw counts>,<stop 0/1>,<reset edge 0/1>`. A received `H` is the hub heartbeat; the alarm LED lights while it is missing for 3 s. Raw counts are uncalibrated.

```sh
arduino-cli compile --fqbn arduino:avr:mega:cpu=atmega2560 code/station1/mega_station1
```
