# MineLoop — Bench Programs

[← Code README](../README.md) · [Bench Wiring](../BENCH-WIRING.md) · [System Design](../../docs/SYSTEM-DESIGN.md) · [Handoff](../../docs/HANDOFF.md)

---

Programs for the bench prototype ([D-12](../../docs/DECISIONS.md)). Station 2 currently runs in **manual grading mode** ([D-24](../../docs/DECISIONS.md)): the operator reads a laboratory nephelometer and enters the turbidity; the controller routes the water. Keep the on-screen label **"MANUAL GRADING – operator reads the lab nephelometer"** visible in any demo or video.

> **Status** — The laptop Control Center starts in receive-only USB monitoring mode. Physical commissioning is pending.

## Layout

| Path | Runs on | What it does |
| :--- | :--- | :--- |
| [Mega firmware](mega_station1/mega_station1.ino) | Station 1 | Raw HX711 readings, stop and reset inputs over USB at 115200 baud. No calibrated weights. |
| [`hub/mineloop_hub.py`](hub/mineloop_hub.py) | Laptop | **Hub.** Web dashboard on port 5000. Station 2: operator enters turbidity, hub decides the grade and commands the Uno over USB with a 1 s heartbeat (`grading_log.csv`). Pit pump: Run/Stop buttons, stop at the level line and on the fill timeout (`pit_log.csv`). |
| [`pit_node/pit_node.ino`](pit_node/pit_node.ino) | NodeMCU (ESP8266) | **Pit node.** Feed-pump relay and level probe. Stops the pump by itself at the level line, when the hub says stop, or when the hub is silent. TEST mode (Serial Monitor) or HUB mode (polls the hub). |
| [`hub/start_hub.bat`](hub/start_hub.bat) | Laptop (Windows) | Double-click for read-only USB monitoring. |
| [`hub/install_autostart.sh`](hub/install_autostart.sh) | Laptop (Linux only) | Installs a `systemd` service so the hub starts at boot. |
| [`../../crm/iot/`](../../crm/iot/README.md) | Laptop | **CRM link (hub agent).** Runs beside the hub as its own program: reads `grading_log.csv`, `pit_log.csv` and `/state`, keeps every event in an offline outbox and sends it to the CRM when online. Read-only towards the hub; never moves an outlet or pump. |
| [`uno_station2/uno_grader/uno_grader.ino`](uno_station2/uno_grader/uno_grader.ino) | Arduino Uno | Outlet servo driven **by the hub** (protocol below). Grade C at power-up and after 5 s of hub silence. Use with the laptop hub. |
| [`uno_station2/uno_ntu_serial/uno_ntu_serial.ino`](uno_station2/uno_ntu_serial/uno_ntu_serial.ino) | Arduino Uno | Stand-alone: the Uno decides the grade from a number typed in the Arduino Serial Monitor or sent by the laptop dashboard. No hub watchdog. |
| [`uno_station2/turbidity_test/turbidity_test.ino`](uno_station2/turbidity_test/turbidity_test.ino) | Arduino Uno | Prints an analog turbidity sensor reading once a second, for calibration (T-02). No servo. |
| [`pit_node_esp32c6/pit_node_esp32c6.ino`](pit_node_esp32c6/pit_node_esp32c6.ino) | ESP32-C6 Super Mini | **Pit node, ESP32-C6 version** ([D-38](../../docs/DECISIONS.md)). Fills the feed jar: pump relay (S) on GPIO20, level probe on GPIO14, tactile STOP button on GPIO3. Stops at the level line, on STOP, after a 2-minute safety timer, or 3 s after its web page goes quiet. Stand-alone (Serial Monitor or its own web page); not yet linked to the hub. Written 2026-12-14, not yet run on hardware. |
| [`uno_station2/uno_ir_grader/uno_ir_grader.ino`](uno_station2/uno_ir_grader/uno_ir_grader.ino) | Arduino Uno | **Demo grader with HW-201 IR threshold sensors** ([D-39](../../docs/DECISIONS.md)). Sensor 1 OUT on D2 (A/B boundary), optional sensor 2 on D3 (B/C boundary); servo on D9. Grade C at start-up and whenever a sensor reads no light. Thresholds are set with each sensor's potentiometer against lab nephelometer samples, so no NTU values are stored. Written 2026-12-14, not yet run on hardware. |
| [`laptop/mineloop_dashboard.html`](laptop/mineloop_dashboard.html) | Laptop (Chrome / Edge) | Dashboard that talks to `uno_ntu_serial.ino` directly over USB using Web Serial. No install. Has a practice mode. |
| [`laptop/grader_server.py`](laptop/grader_server.py) | Laptop (Python) | Earlier laptop version of the hub for `uno_grader.ino`. Superseded by `hub/mineloop_hub.py`; kept as a simpler fallback. |

## Diagrams

Breadboard build sheets for every board, the whole bench and one combined circuit are in [`../diagrams/bench/`](../diagrams/bench/README.md).

## ESP32-C6 pit node (alternative to the NodeMCU)

**Arduino IDE:** install *esp32 by Espressif* 3.x; Board *ESP32C6 Dev Module*; **USB CDC On Boot: Enabled** (otherwise the Serial Monitor stays blank). Serial Monitor 115200 baud, *Newline*. Set `USE_WIFI false` for a first test, or type the hotspot name and password on your own computer only.

**Wiring:** GPIO20 → relay S, 5V → relay 5V, GND → relay G; GPIO14 → probe screw 1, GND → probe screw 2; GPIO3 → STOP tactile switch → GND. Pump: 12 V + → relay COM, relay NO → pump +, pump − → 12 V −, NC empty. Avoid GPIO 4, 5, 8, 9, 15 (strapping/LEDs) and 12, 13 (USB).

**Tests:** `r` relay click (pump in water), `?` status (probe dry / wet), `p` start fill, dip the probe or press STOP to stop, `s` stop. If the relay works the wrong way round, set `RELAY_ON` to `LOW`.

**STOP is a program button** ([D-40](../../docs/DECISIONS.md)): if the board hangs it cannot stop the pump, so keep the 12 V plug within reach and add a 3 A+ rocker switch in the 12 V + wire before the demo.

## Grade limits are kept local

The NTU limits for Grade A and Grade B are **bench working values** and stay out of the repository ([AGENTS.md](../../AGENTS.md) scale policy, [D-16](../../docs/DECISIONS.md), [D-25](../../docs/DECISIONS.md)). Take them from the latest grading test record under [`research/`](../../research/README.md) and set them on each machine:

- **Python (hub, `grader_server.py`):** copy `grade_limits.example.json` to `grade_limits.json` in the same folder and fill in `grade_a_below` and `grade_b_up_to`. Environment variables `MINELOOP_GRADE_A_BELOW` and `MINELOOP_GRADE_B_UP_TO` override the file. The program refuses to start without them.
- **Uno stand-alone sketch:** copy `grade_limits.example.h` to `grade_limits.h` in the sketch folder and set both values. The sketch will not compile until they are set. The Uno prints them at start-up (`LIMITS a b`), and the laptop dashboard reads that line.
- **Laptop dashboard in practice mode:** type the two values in the *A below* / *B up to* boxes.

`grade_limits.json`, `grade_limits.h`, `pit_config.h`, `grading_log.csv` and `pit_log.csv` are gitignored.

Rule used everywhere: value **below A** → Grade A; value **up to B** → Grade B; above B, `x` (meter over range), blank or anything unreadable → **Grade C**.

## Build the pit node (NodeMCU)

**Parts:** NodeMCU, 5 V relay module, the feed pump and its own power supply, two stainless-steel screws and wire for the level probe, e-stop (normally-closed) in the pump power line, USB cable and charger for the NodeMCU.

**Wiring** (also in [`../BENCH-WIRING.md`](../BENCH-WIRING.md#nodemcu--pit-node)):

| NodeMCU | Goes to |
| :--- | :--- |
| D1 | Relay IN |
| VIN | Relay VCC |
| G | Relay GND |
| D2 | Level-probe screw 1 |
| G | Level-probe screw 2 |

Pump power: supply + → e-stop → relay COM; relay NO → pump +; pump − → supply −. Check the pump's voltage label and use a matching supply. Until the e-stop is fitted, keep the pump supply's plug within reach.

**Level probe:** two stainless screws through the feed-vessel lid, tips at the fill line, about 2 cm apart. Water touching both tips pulls D2 low. If it does not switch reliably, add a pull-up resistor (a few hundred kΩ to 1 MΩ) from D2 to the NodeMCU's 3V pin.

**Relay note:** the sketch switches an active-LOW relay open-drain (pin LOW = on, pin released = off), so 5 V relay modules switch off properly from the 3.3 V NodeMCU. For an active-HIGH module set `RELAY_ACTIVE_LOW 0`.

**Arduino IDE setup:** add the ESP8266 boards (Preferences → Additional boards URL `http://arduino.esp8266.com/stable/package_esp8266com_index.json`, then Boards Manager → *esp8266*). Board: *NodeMCU 1.0 (ESP-12E Module)*. Copy `pit_config.example.h` to `pit_config.h` in the sketch folder.

**Step 1 — TEST mode (no hub):** leave `HUB_HOST ""`. Wi-Fi is switched fully off in this mode; the Wi-Fi name and password in `pit_config.h` are only used in HUB mode. (A network still appearing from the ESP is a leftover from an older sketch; this sketch clears it.) Upload, open Serial Monitor at **115200** baud with *Newline*.
1. Status prints every second: `LEVEL ok  PUMP off`.
2. Type `run` → relay clicks, pump runs, on-board LED lights. Type `stop` → it stops.
3. Dip both probe tips in sludge water → `LEVEL full -> pump off` within about a second; `run` is now refused.
4. Leave a run going → it stops by itself after `TEST_RUN_MAX_S`.

**Hub mode** requires the [shared library](MineLoopPit/MineLoopPit.h). Build either pit sketch with Arduino CLI option `--library code/bench/MineLoopPit` from the repository root. Copy the NodeMCU example as an untracked `pit_config.h` in the selected sketch folder. Configure the private laptop address, network and matching random PIT_KEY (at least 32 hex characters). The pit uses signed POST on port 5001. The standalone demos do not validate this path.

[Historical pit diagram](pit_node/wiring.png) is a draft. Verify actual hardware against the current wiring plan before commissioning.

## Wiring (Station 2)

- Servo signal (orange) → Uno **D9** (right-hand digital header).
- Servo red / brown → separate 5 V supply (bench power board) with a 470 µF capacitor across it; supply GND joined to Uno GND.
- Servo angles: Grade A 30°, Grade B 90°, Grade C 150°.

Full bench wiring: [`../BENCH-WIRING.md`](../BENCH-WIRING.md).

## Hub ↔ Uno serial protocol (`uno_grader.ino`)

USB serial, 9600 baud, 8-N-1.

| Direction | Message | Meaning |
| :--- | :--- | :--- |
| Hub → Uno | `A` / `B` / `C` (one character) | Move outlet to that grade. |
| Hub → Uno | `H` | Heartbeat, sent every 1 s. |
| Uno → Hub | `READY` | Uno started; outlet at C. |
| Uno → Hub | `OUTLET X` | Outlet is now at grade X (confirmation). |
| Uno → Hub | `LINK <sequence> <grade>` | Heartbeat reply with advancing sequence and reported grade. |
| Uno → Hub | `FAULT LINK_LOST` | No message for 5 s; outlet forced to C, on-board LED lit. |

## Set up the laptop hub

<a id="practice"></a>

<a id="disconnected-dashboard"></a>

### USB monitoring

Double-click `hub/start_hub.bat` on Windows or run from the repository root with Python 3, Flask and pyserial installed.

```sh
python code/bench/hub/mineloop_hub.py --port none
```

Open [the local console](http://127.0.0.1:5000) without signing in and check the USB read-only banner. The monitor scans for USB serial devices every two seconds and listens without sending commands. Opening a port can reset some boards. Use only on an isolated bench. Stop the monitor before handing ports to another program.

Overview, Health and Signals list COM ports. Each station page shows its port, fresh readings and recent signals. Recognized Uno and Mega IDs, named pit boards and Espressif USB Serial/JTAG candidates are monitored automatically. A USB ID alone cannot verify firmware. A station shows readings only after receiving a matching report. Bluetooth ports are excluded. Generic adapters (including CH340) may be modems. Assign a known adapter to Pit, Mega or Uno with the station selector. Ignore releases a device. If multiple ports claim one station, ignore the duplicates. Assignments clear on removal or restart.

The Mega streams raw counts and stop state. The NodeMCU sends LEVEL and PUMP lines. The updated ESP32-C6 emits `PIT <sequence> <full> <relay> <stop>` over USB. The updated Uno repeats its OUTLET report while the control link is down. Older sketches may be silent. Reported output states do not confirm physical movement or flow. The USB monitor never sends heartbeats, changes the watchdog or enables actuators.

Leave the production agent stopped. Use Ctrl+C to exit. On a real bench the laptop opens in read-only mode. Unlock Controls for hardware actions and exports. LAN users must sign in before viewing.

For automated checks with the backend and IoT test dependencies installed, run `python -m pytest code/bench/hub crm/iot/tests` and run `python -m pytest` inside `crm/backend`. The end-to-end test uses a temporary local CRM and dry-run messaging.

### Hardware prerequisites

Keep equipment isolated pending qualified verification of the independent cutoff, stop circuit and interlocks. Firmware reports cannot prove flow, position or physical isolation. Bench mode needs pyserial, local grade limits, distinct Uno and Mega ports (`--port` and `--mega`), MINELOOP_OPERATOR_PASSWORD and PIT_KEY. Set HUB_LAN to a private IPv4 interface with prefix and HUB_CERT and HUB_TLS_KEY to TLS files for authenticated LAN access. Linux autostart reads /etc/mineloop/control.env. Keep all credentials outside Git. Leave CUTOFF_VERIFIED unset until physical verification. Startup is locked and requires local reset. CRM access remains read-only for equipment.

## Run without the hub

- **Arduino IDE only:** upload `uno_ntu_serial.ino` (with `grade_limits.h`), open Serial Monitor at 9600 baud with *Newline*, type the reading and press Enter.
- **Laptop dashboard:** keep `uno_ntu_serial.ino` on the Uno, close the Serial Monitor, open `laptop/mineloop_dashboard.html` in Chrome or Edge and click **Connect Uno**.

## Remaining work

Physical commissioning, calibration, automatic batch sequencing, volume accounting and live alert verification remain open. The separate [CRM agent](../../crm/iot/README.md) queues log events and component health.

## Station pages and firmware checks

Start the [USB monitor](#usb-monitoring). Keep the hub folder intact, including the pages and ui directories. In authenticated bench mode select Pit for relay requests, Station 1 for Mega counts and reset, or Station 2 for manual grading. Signals filters recent hub transmissions and station reports. Pause freezes only the display. The Mega receives an automatic heartbeat and has no software actuator command. Simulation is confined to automated tests.

Install Arduino CLI on PATH or use the per-user Windows Arduino IDE installation. Install Arduino AVR Boards, Servo, the Espressif ESP32 core and the ESP8266 core. After editing a local sketch, open Firmware in the USB monitor and select Compile & verify. Alternatively, run these commands from the repository root with Flask and pytest available.

```sh
python -m pytest code/bench/hub -q
python code/bench/hub/firmware.py all
```

Replace all with mega, uno, c6 or nodemcu to check one board. Run a single compiler workflow at a time. Review compiler errors in the terminal. The ignored hub/practice/builds directory contains local ZIPs with the sketch, check binary and SHA-256 manifest. The dashboard checks the package against current source and flags edits. Checksums detect changes but do not authenticate releases.

Pit builds use pit_config.example.h. Never install check binaries on operating equipment. Review the intended board, site settings and rollback baseline separately, then rebuild with private site configuration for supervised installation. Verify interlocks and board feedback before enabling equipment. The dashboard cannot upload firmware.
