# Pit — NodeMCU (ESP8266) pit node

[← Code](../README.md) · [Bench wiring](../BENCH-WIRING.md) · [Hub](../hub/README.md)

[`pit_node`](pit_node/pit_node.ino) drives the feed pump relay and reads the level probe on a NodeMCU ESP8266 ([D-29](../../docs/DECISIONS.md)). The pump stops at once when the probe reads full, and the node never starts the pump on its own.

- **Hub mode** (`HUB_HOST` set): every second the node sends a signed `POST /node/pit` to the hub on port 5001 and runs the pump only while the hub answers `run`. No valid answer within the watchdog time turns the pump off.
- **Test mode** (`HUB_HOST ""`): type `run` or `stop` in the Serial Monitor at 115200 baud.

Copy `pit_config.example.h` to an untracked `pit_config.h` in the sketch folder and set the private network, hub address and a random `PIT_KEY` (at least 32 hex characters). The signing code is the shared [`MineLoopPit`](MineLoopPit/MineLoopPit.h) library:

```sh
arduino-cli compile --fqbn esp8266:esp8266:nodemcuv2 --library code/station3/MineLoopPit code/station3/pit_node
```

Over USB the node prints `LEVEL <full|ok>  PUMP <on|off>` lines, which the hub's USB monitor shows on the Pit page.

## Uno backup — if the NodeMCU is not working

[`uno_pit`](uno_pit/uno_pit.ino) runs the same pump relay and level probe on an Arduino Uno ([D-64](../../docs/DECISIONS.md)). The Uno has no Wi-Fi, so it cannot get signed run permits from the hub: it works in **TEST mode only**.

| Uno pin | Connects to |
| --- | --- |
| D7 | Relay module IN (active-LOW by default; set `RELAY_ACTIVE_LOW` in the sketch) |
| 5V / GND | Relay module VCC / GND |
| D2 and GND | Level-probe screws |
| D13 (on-board LED) | Lit while the pump runs |

- Serial Monitor at **115200 baud**, *Newline* line ending: type `run` or `stop`.
- The pump is off at power-up and after every reset. It stops at once on the first wet probe reading, will not start while the probe is wet, and stops by itself after 60 s (`TEST_RUN_MAX_S`). The pump power still goes through the normally-closed e-stop.
- It prints the same `LEVEL … PUMP …` line as the NodeMCU each second. The hub's USB monitor identifies any genuine Uno as Station 2, so set this port to **Pit** on the Overview page (and keep the Station 2 Uno on its own port). The hub cannot run the pump through it in bench mode.

```sh
arduino-cli compile --fqbn arduino:avr:uno code/station3/uno_pit
```
