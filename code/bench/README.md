# MineLoop — Bench Programs

[← Code README](../README.md) · [Bench Wiring](../BENCH-WIRING.md) · [System Design](../../docs/SYSTEM-DESIGN.md) · [Handoff](../../docs/HANDOFF.md)

---

Programs for the bench prototype ([D-12](../../docs/DECISIONS.md)). Station 2 currently runs in **manual grading mode** ([D-24](../../docs/DECISIONS.md)): the operator reads a laboratory nephelometer and enters the turbidity; the controller routes the water. Keep the on-screen label **"MANUAL GRADING – operator reads the lab nephelometer"** visible in any demo or video.

> **Status:** written 2026-12-09, tested in practice mode (no hardware) only. Not yet verified on the real Uno and Raspberry Pi. Log the bring-up result as a test record (T-03, T-04 in the [Test Plan](../../docs/TEST-PLAN.md)).

## Layout

| Path | Runs on | What it does |
| :--- | :--- | :--- |
| [`pi_hub/mineloop_hub.py`](pi_hub/mineloop_hub.py) | Raspberry Pi | **Hub step 1.** Web dashboard on port 5000; operator enters turbidity; hub decides the grade and commands the Uno over USB; 1 s heartbeat; logs every entry to `grading_log.csv`. |
| [`pi_hub/install_autostart.sh`](pi_hub/install_autostart.sh) | Raspberry Pi | Installs a `systemd` service so the hub starts at boot. |
| [`uno_station2/uno_grader/uno_grader.ino`](uno_station2/uno_grader/uno_grader.ino) | Arduino Uno | Outlet servo driven **by the hub** (protocol below). Grade C at power-up and after 5 s of hub silence. Use with the Pi hub. |
| [`uno_station2/uno_ntu_serial/uno_ntu_serial.ino`](uno_station2/uno_ntu_serial/uno_ntu_serial.ino) | Arduino Uno | Stand-alone: the Uno decides the grade from a number typed in the Arduino Serial Monitor or sent by the laptop dashboard. No hub watchdog. |
| [`uno_station2/turbidity_test/turbidity_test.ino`](uno_station2/turbidity_test/turbidity_test.ino) | Arduino Uno | Prints an analog turbidity sensor reading once a second, for calibration (T-02). No servo. |
| [`laptop/mineloop_dashboard.html`](laptop/mineloop_dashboard.html) | Laptop (Chrome / Edge) | Dashboard that talks to `uno_ntu_serial.ino` directly over USB using Web Serial. No install. Has a practice mode. |
| [`laptop/grader_server.py`](laptop/grader_server.py) | Laptop (Python) | Earlier laptop version of the hub for `uno_grader.ino`. Superseded by the Pi hub; kept for laptop-only runs. |

## Grade limits are kept local

The NTU limits for Grade A and Grade B are **bench working values** and stay out of the repository ([AGENTS.md](../../AGENTS.md) scale policy, [D-16](../../docs/DECISIONS.md), [D-25](../../docs/DECISIONS.md)). Take them from the latest grading test record under [`research/`](../../research/README.md) and set them on each machine:

- **Python (hub, `grader_server.py`):** copy `grade_limits.example.json` to `grade_limits.json` in the same folder and fill in `grade_a_below` and `grade_b_up_to`. Environment variables `MINELOOP_GRADE_A_BELOW` and `MINELOOP_GRADE_B_UP_TO` override the file. The program refuses to start without them.
- **Uno stand-alone sketch:** copy `grade_limits.example.h` to `grade_limits.h` in the sketch folder and set both values. The sketch will not compile until they are set. The Uno prints them at start-up (`LIMITS a b`), and the laptop dashboard reads that line.
- **Laptop dashboard in practice mode:** type the two values in the *A below* / *B up to* boxes.

`grade_limits.json`, `grade_limits.h` and `grading_log.csv` are gitignored.

Rule used everywhere: value **below A** → Grade A; value **up to B** → Grade B; above B, `x` (meter over range), blank or anything unreadable → **Grade C**.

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

## Set up the Raspberry Pi hub

1. **Network:** the Pi and the operator laptop join the same hotspot. A Raspberry Pi 3 needs a **2.4 GHz** hotspot.
2. **Log in:** `ssh <user>@<pi-address>` from the laptop (enable SSH on the Pi if refused: `sudo raspi-config` → Interface Options → SSH).
3. **Copy:** `scp -r code/bench/pi_hub <user>@<pi-address>:~/mineloop` (or use a USB drive).
4. **Install:** `sudo apt install -y python3-flask python3-serial`, then `sudo usermod -a -G dialout $USER` and reboot.
5. **Limits:** in `~/mineloop`, copy `grade_limits.example.json` to `grade_limits.json` and set the values.
6. **Uno:** upload `uno_grader.ino` from the laptop, then move the Uno's USB cable to the Pi.
7. **Run:** `python3 mineloop_hub.py` (practice without the Uno: `--port none`). Open `http://<pi-address>:5000` on the laptop. "Uno link: connected" means ready.
8. **Start at boot (optional):** `bash install_autostart.sh`. Manage with `sudo systemctl stop|start|restart mineloop` and `journalctl -u mineloop -n 20`.

**Quick test:** enter one value below the A limit, one between the limits, one above the B limit, then `x`. The outlet should go A, B, C, C.

**Fail-safe test (T-04):** stop the hub (`Ctrl+C`, or `sudo systemctl stop mineloop`). Within 5 s the Uno moves the outlet to C and lights its LED. (Pulling the Uno's USB cable from the Pi only powers the Uno off, so it does not show the watchdog.)

## Run without the Pi

- **Arduino IDE only:** upload `uno_ntu_serial.ino` (with `grade_limits.h`), open Serial Monitor at 9600 baud with *Newline*, type the reading and press Enter.
- **Laptop dashboard:** keep `uno_ntu_serial.ino` on the Uno, close the Serial Monitor, open `laptop/mineloop_dashboard.html` in Chrome or Edge and click **Connect Uno**.

## Still to write

Mega Station 1 (load cells, button, e-stop sense), NodeMCU pit node (pump relay, level probe) and the hub extensions for them, SMS through [`../send_sms.py`](../send_sms.py), and the CRM event outbox. See [`../../docs/SYSTEM-DESIGN.md`](../../docs/SYSTEM-DESIGN.md).
