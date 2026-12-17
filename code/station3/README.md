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
