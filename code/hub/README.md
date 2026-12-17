# Hub — MineLoop control center (Rust, laptop and Raspberry Pi)

[← Code](../README.md) · [Station 1 (Mega)](../station1/README.md) · [Station 2 (Uno)](../station2/README.md) · [Station 3 (Pit)](../station3/README.md) · [GSM](../gsm/README.md) · [Bench wiring](../BENCH-WIRING.md) · [Handoff](../../docs/HANDOFF.md)

---

One Rust program, `mineloop-hub`, runs the bench on the Windows laptop and on the Raspberry Pi ([D-61](../../docs/DECISIONS.md)). It serves the dashboard on port 5000, talks to the Uno and the Mega over USB, answers the NodeMCU pit node, and writes the logs that the [CRM agent](../../crm/iot/README.md) reads. The pages and styles in [`web/`](web/) are built into the program.

Station 2 runs in **manual grading mode** ([D-24](../../docs/DECISIONS.md)): the operator reads a laboratory nephelometer and enters the turbidity, and the hub routes the water. Keep the label **"MANUAL GRADING – operator reads the lab nephelometer"** visible in any demo or video.

> **Status:** USB monitoring was checked on the laptop on 2026-12-17 (Mega on COM14 and Uno on COM17 found, the CH340 modem set to Ignore). Bench mode with heartbeats, and any run on a Raspberry Pi, are not verified yet.

## Build

Install Rust from [rustup.rs](https://rustup.rs), then from `code/`:

```sh
cargo build --release -p mineloop-hub     # code/target/release/mineloop-hub(.exe)
```

For the Pi, build on the Pi itself with the same commands (Raspberry Pi OS 64-bit or 32-bit), or cross-build with [`cargo zigbuild`](https://github.com/rust-cross/cargo-zigbuild) for `aarch64-unknown-linux-gnu` or `armv7-unknown-linux-gnueabihf`. Cross-builds have not been tried yet.

## Run

| Mode | Command | What it does |
| :--- | :--- | :--- |
| USB monitor | `mineloop-hub --port none` or double-click [`start_hub.bat`](start_hub.bat) | Scans USB every 2 s. Station monitoring is receive-only. GSM queries require a confirmed assignment. |
| Bench | `mineloop-hub --port COM17 --mega COM14` | Controls Station 2 and the pit pump. Needs local grade limits, `MINELOOP_OPERATOR_PASSWORD` (12+ characters) and `PIT_KEY`. Starts locked; reset at the hub. Add `--pit-uno <port>` to run the pit through the [Uno backup](../station3/README.md#uno-backup--if-the-nodemcu-is-not-working) over USB instead of the NodeMCU. |
| Firmware check | `mineloop-hub --check-firmware all` | Compile-checks the Mega, Uno, NodeMCU and Uno pit backup sketches with `arduino-cli` and exits. Never uploads. |

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). From the same machine the dashboard opens without signing in, read-only. Hardware commands and exports need the operator password. Other machines on the LAN can connect only when `HUB_LAN` (a private IPv4 address with prefix, for example `192.168.1.20/24`), `HUB_CERT` and `HUB_TLS_KEY` are set; they get HTTPS and must sign in. The pit node posts to port 5001 on the same LAN address.

Other options: `--no-uno`, `--web-port`, `--pump-max-run` (seconds, default 120), `--data-dir` (env `MINELOOP_HUB_DATA`), `--code-dir` (env `MINELOOP_CODE_DIR`, the folder with the sketches). Run `mineloop-hub --help` for the full list. Ports can also come from `UNO_PORT` and `MEGA_PORT`.

Leave `CUTOFF_VERIFIED` unset until a qualified person has checked the independent cutoff, stop circuit and interlocks. Firmware reports cannot prove flow, position or isolation.

### USB monitor

Recognised Uno and Mega USB IDs and boards named NodeMCU are assigned automatically. Assign generic adapters on Overview under USB connections. Choose Ignore to release a port. Use `--ignore-usb COM14` to skip a port from startup (repeatable). If two ports claim one station, the hub listens to neither until one is ignored. Assignments clear when a device is removed or the hub restarts. Opening a port can reset some boards, so use this only on an isolated bench and stop the hub before handing ports to another program.

**GSM status** — Confirm which generic adapter connects to the modem. CH340 identifies the adapter only. Select GSM for that port and confirm to start AT status checks every 15 seconds. Health shows modem response, SIM readiness, network registration and signal strength (CSQ). The hub uses the shared modem lock and the process environment variable `MINELOOP_SMS_BAUD` (default 9600). Only one modem can be selected. Ignore stops future checks. A check already underway may finish. While assigned, this report replaces the external modem.json view. This does not send SMS or configure CRM delivery.

### Station sensor readings

On Overview select **Mega** for normal station frames or **Mega TFT** for a display sketch that prints tare changes or grams at 9600 baud. Grams are shown only when the board reports them. The TFT sketch does not provide E-stop or reset telemetry. Keep it separate from control firmware.

Select **Uno** for the outlet grader or the separate optical test sketches. ADC counts, voltage and IR test grades are diagnostic only and never supply a manual NTU measurement. **Pit** shows the reported probe and relay state. The stop input requires explicit feedback. Missing or stale samples show a dash. Relay status cannot establish pump flow.

### Manual NTU in USB monitor mode

Open Station 2, enter the lab nephelometer reading and optional batch ID, then select **Save reading**. This works without a connected Uno. The laptop timestamps each sample and stores it in `manual_ntu.jsonl` in the hub data folder. The chart shows the latest 60 readings and the list shows the latest five after restart.

Local `POST /api/manual-ntu` accepts a JSON number `ntu` (finite and non-negative) and optional string `batch` (up to 40 characters). The response and local monitor `/state` expose `manualNtu` with the latest samples in time order. Each saved sample has **Edit** and **Delete** buttons (D-83): posting `at` with `ntu`/`batch` replaces that sample, and `at` with `"delete": true` removes it after confirmation. These records never request a grade or enter the CRM grading log. Authorized bench grading remains separate.

### Supervised firmware upload

In local USB monitor mode, open Firmware and use **Show code** to review a local sketch. Check packages use example settings. For NodeMCU, configure the private station3/pit_node/pit_config.h separately. The viewer never shows that local header.

Stop equipment and physically isolate actuator power. Verify the board and USB cable, especially for generic adapters and the two Uno roles. On Overview choose **Ignore** to release that port. In Firmware select **Upload code**, select the released port, confirm isolation and type the displayed phrase. Arduino CLI builds fresh from local sources and attempts upload with verification. Keep power isolated if the job fails. Inspect board operation before returning to service. Reassign the port on Overview when ready.

## Data folder

Default `code/hub/data/` (gitignored). It holds:

| File | Written by | Read by |
| :--- | :--- | :--- |
| `grading_log.csv`, `pit_log.csv` | Hub | CRM agent (`MINELOOP_HUB_LOG_DIR`) |
| `history.jsonl` | Hub | Hub (Activity page, `/history.csv`) |
| `grade_limits.json` | You | Hub (copy [`grade_limits.example.json`](grade_limits.example.json)) |
| `modem.json` | `mineloop-sms status --out` ([GSM](../gsm/README.md)) | Hub health page |
| `sync.json` | CRM agent | Hub health page |
| `builds/` | Firmware checks | Firmware page |

The grade limits are bench working values and stay out of the repository ([AGENTS.md](../../AGENTS.md), [D-16](../../docs/DECISIONS.md), [D-25](../../docs/DECISIONS.md)). `MINELOOP_GRADE_A_BELOW` and `MINELOOP_GRADE_B_UP_TO` override the file. Rule: below A → Grade A; up to B → Grade B; above B, `x`, blank or unreadable → Grade C.

## Start at boot

- **Windows laptop:** put a shortcut to `start_hub.bat` in the Startup folder (`shell:startup`).
- **Raspberry Pi / Linux:** put the settings in `/etc/mineloop/control.env` (root-only, never in Git), then run [`install_autostart.sh`](install_autostart.sh) once from this folder. It installs the `mineloop` systemd service.

## Serial protocols

- Uno (9600 baud): hub sends `A`, `B`, `C` and the heartbeat `H` every second; the Uno answers `READY`, `OUTLET X`, `LINK <n> X` and `FAULT LINK_LOST`. See [Uno](../station2/README.md).
- Mega (115200 baud): the Mega sends `seq,raw,stop,reset` every 250 ms; the hub sends `H`. See [Mega](../station1/README.md).
- NodeMCU: signed `POST /node/pit` on port 5001 in hub mode; `LEVEL … PUMP …` lines over USB. See [Pit](../station3/README.md).
- Uno backup pit (115200 baud, `--pit-uno`): the Uno sends `PIT <boot> <seq> <full> <pump>` every second; the hub answers each frame with `R` or `S`. See [Pit](../station3/README.md#uno-backup--if-the-nodemcu-is-not-working).

## Source map

| File | Job |
| :--- | :--- |
| [`src/main.rs`](src/main.rs) | Command line, start-up checks, serial workers, web servers |
| [`src/center.rs`](src/center.rs) | Safety core: watchdog, startup lock, safe stop, grading, pump, reset |
| [`src/usb.rs`](src/usb.rs) | Read-only USB discovery and frame parsing |
| [`src/web.rs`](src/web.rs) | Routes, sign-in, request checks, signed pit endpoint |
| [`src/health.rs`](src/health.rs) | Component health and host metrics |
| [`src/firmware.rs`](src/firmware.rs) | `arduino-cli` compile checks and review packages |
| [`src/history.rs`](src/history.rs) | Event history and CSV export |

## Ask MineLoop

Set `GEMINI_API_KEY` (and `DEEPGRAM_API_KEY` for voice STT/TTS; optional `DEEPGRAM_STT_MODEL`, default `nova-3`, and `DEEPGRAM_TTS_MODEL`, default `aura-2-thalia-en`) in the laptop process environment or gitignored `code\hub\.env`, then restart the rebuilt hub. Open the dashboard on localhost. Build from the repository checkout because the binary embeds `crm/frontend/src/lib/assistant.js`. Gemini 3.1 Flash-Lite and Deepgram require internet access. Only the page label, voice audio, and recent conversation are sent on submission. Keep sensitive information out of chat. Clear chat removes local history. The assistant cannot act on equipment or records.

## Start at logon (Windows)

`powershell -File code\hub\autostart.ps1 -Install` registers the **MineLoop Hub Autostart** task (D-83). At each logon it loads `code\hub\.env` (gitignored, holds `GEMINI_API_KEY`), starts the hub hidden with `--port none` and runs the read-only `crm\iot\status_sync.py` every 30 s. Logs go to `code\hub\data\autostart-*.log`. Remove it with `-Uninstall`.

### Demo and prod mode

Set `MINELOOP_HUB_MODE` in `code\hub\.env` (see [`.env.example`](.env.example)), then restart the hub (D-84):

- `prod` (default): real boards, real data folder.
- `demo`: simulated boards with synthetic limits and data under `data\practice`. Requires `--port none` (the autostart always passes it). Demo state reports `practice: true`, so the status sync never sends it to the CRM. Demo fills every reading and component (scale, turbidity, IR, a lab sample about once a minute), so no field shows a dash or Unknown.

The same switch is available as `--mode demo|prod`.
