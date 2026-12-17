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

[`uno_pit`](uno_pit/uno_pit.ino) runs the same pump relay and level probe on an Arduino Uno ([D-64](../../docs/DECISIONS.md), [D-65](../../docs/DECISIONS.md)). It talks to the hub over USB instead of Wi-Fi.

| Uno pin | Connects to |
| --- | --- |
| D7 | Relay module IN (active-LOW by default; set `RELAY_ACTIVE_LOW` in the sketch) |
| 5V / GND | Relay module VCC / GND |
| D2 and GND | Level-probe screws |
| D13 (on-board LED) | Lit while the pump runs |

- **Hub mode:** start the hub with `--pit-uno <port>` (or `PIT_UNO_PORT`). Every second the Uno sends `PIT <boot> <seq> <full 0/1> <pump 0/1>` at 115200 baud and the hub answers `R` (run) or `S` (stop), using the same rules as the NodeMCU's signed answer. The pump runs only while the latest answer is `R`; no answer for 3 s turns it off. With `--pit-uno` set, the hub does not serve the NodeMCU endpoint on port 5001 and does not need `PIT_KEY` or `HUB_LAN` for the pit.
- **Test mode:** before the hub answers, type `run` or `stop` in the Serial Monitor (115200 baud, *Newline*). A run stops by itself after 60 s (`TEST_RUN_MAX_S`). Once the hub has answered, typed commands are refused until the Uno is reset.
- In both modes the pump is off at power-up and after every reset, stops at once on a wet probe and will not start while wet. The pump power still goes through the normally-closed e-stop.
- It also prints the `LEVEL … PUMP …` status line each second. In the read-only USB monitor the hub identifies any genuine Uno as Station 2, so set this port to **Pit** on the Overview page.

```sh
arduino-cli compile --fqbn arduino:avr:uno code/station3/uno_pit
mineloop-hub --port COM17 --mega COM14 --pit-uno COM18     # example ports
```
