# MineLoop — Bench Programs

[← Code README](../README.md) · [Bench Wiring](../BENCH-WIRING.md) · [System Design](../../docs/SYSTEM-DESIGN.md) · [Handoff](../../docs/HANDOFF.md)

---

Programs for the bench prototype ([D-12](../../docs/DECISIONS.md)). Station 2 currently runs in **manual grading mode** ([D-24](../../docs/DECISIONS.md)): the operator reads a laboratory nephelometer and enters the turbidity; the controller routes the water. Keep the on-screen label **"MANUAL GRADING – operator reads the lab nephelometer"** visible in any demo or video.

> **Status:** written 2026-12-09, tested in practice mode (no hardware) only. Not yet verified on the real Uno. Log the bring-up result as a test record (T-03, T-04 in the [Test Plan](../../docs/TEST-PLAN.md)).

## Layout

| Path | Runs on | What it does |
| :--- | :--- | :--- |
| [`hub/mineloop_hub.py`](hub/mineloop_hub.py) | Laptop | **Hub.** Web dashboard on port 5000. Station 2: operator enters turbidity, hub decides the grade and commands the Uno over USB with a 1 s heartbeat (`grading_log.csv`). Pit pump: Run/Stop buttons, stop at the level line and on the fill timeout (`pit_log.csv`). |
| [`pit_node/pit_node.ino`](pit_node/pit_node.ino) | NodeMCU (ESP8266) | **Pit node.** Feed-pump relay and level probe. Stops the pump by itself at the level line, when the hub says stop, or when the hub is silent. TEST mode (Serial Monitor) or HUB mode (polls the hub). |
| [`hub/start_hub.bat`](hub/start_hub.bat) | Laptop (Windows) | Double-click to install what the hub needs and start it. |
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

**Step 2 — HUB mode:** set `HUB_HOST` to the laptop's address on the hotspot (the hub prints it at start) and the hotspot name and password; upload again. Run the hub on the laptop (add `--no-uno` if Station 2 is not plugged in). On the dashboard the **Pit pump** panel shows *Node: connected*.
1. **Run pump** → pump runs; it stops by itself at the level line.
2. **Stop pump** → stops at once.
3. Fill timeout: block the level from rising → the hub stops the pump after `--pump-max-run` seconds and shows *FILL TIMEOUT*.
4. Watchdog (T-04): while running, stop the hub (`Ctrl+C`) → the node switches the pump off within the watchdog time and prints `HUB silent -> pump off`.

Every run and stop is logged in `pit_log.csv` on the laptop.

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
| Uno → Hub | `LINK OK` | First message or heartbeat received after start or after a fault. |
| Uno → Hub | `FAULT LINK_LOST` | No message for 5 s; outlet forced to C, on-board LED lit. |

## Set up the laptop hub

Windows steps ([D-53](../../docs/DECISIONS.md)). On Linux or macOS use `python3` in place of `py`.

1. **Python:** install Python 3.9 or newer from python.org (keep the *py launcher* option ticked).
2. **Uno:** upload `uno_grader.ino` with the Arduino IDE, then close the Serial Monitor (only one program can use the port). Leave the Uno plugged into the laptop.
3. **Start:** double-click `code/bench/hub/start_hub.bat`. The first run installs Flask and pyserial, creates `grade_limits.json` and opens it: set the two limits, save, and start it again. If you already had a `grade_limits.json` in the old `pi_hub` folder, copy it and any `.csv` logs across.
4. **Dashboard:** open `http://localhost:5000`. "Uno link: connected" means ready. Practice without the Uno: `start_hub.bat --port none`.
5. **Several USB boards:** the hub finds a genuine Uno next to the Mega and the GSM adapter. If it says *More than one USB board could be the Uno* (common with clone boards), start it with the Uno's port, for example `start_hub.bat --port COM5`. Port names are in Device Manager → Ports.
6. **Phone and pit node:** put the laptop on the same 2.4 GHz hotspot and use the address the hub prints. When Windows asks, allow Python through the firewall for that network; otherwise the pit node cannot reach the hub.
7. **Keep it awake:** plug in the charger and turn off sleep. After a sleep or an unplugged Uno, restart the hub.
8. **Start at sign-in (optional):** put a shortcut to `start_hub.bat` in the folder that opens with `Win+R` → `shell:startup`. On Linux run `bash install_autostart.sh`.

**Quick test:** enter one value below the A limit, one between the limits, one above the B limit, then `x`. The outlet should go A, B, C, C.

**Fail-safe test (T-04):** stop the hub (`Ctrl+C`). Within 5 s the Uno moves the outlet to C and lights its LED. (Pulling the Uno's USB cable from the laptop only powers the Uno off, so it does not show the watchdog.)

## Run without the hub

- **Arduino IDE only:** upload `uno_ntu_serial.ino` (with `grade_limits.h`), open Serial Monitor at 9600 baud with *Newline*, type the reading and press Enter.
- **Laptop dashboard:** keep `uno_ntu_serial.ino` on the Uno, close the Serial Monitor, open `laptop/mineloop_dashboard.html` in Chrome or Edge and click **Connect Uno**.

## Still to write

Mega Station 1 (load cells, button, e-stop sense) and its hub extension, the batch state machine, SMS through [`../send_sms.py`](../send_sms.py), and the CRM event outbox. See [`../../docs/SYSTEM-DESIGN.md`](../../docs/SYSTEM-DESIGN.md).
