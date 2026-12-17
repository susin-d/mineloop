# MineLoop — Team Handoff

[← Root README](../README.md) · [System Design](SYSTEM-DESIGN.md) · [Decision Log](DECISIONS.md) · [Test Plan](TEST-PLAN.md) · [Glossary](GLOSSARY.md) · [Bench Wiring](../code/BENCH-WIRING.md)

---

## Station circuit diagrams (2026-12-17)

Added one SVG circuit diagram per station in [docs/circuits](circuits/README.md): Station 1 Mega (HX711, load cell, TFT shield, tare button), Station 2 Uno (turbidity sensor, SG90, relay and 12 V filtrate pump through the shared E-stop), Station 3 NodeMCU pit node with the Uno backup, and the hub/GSM links. Pins follow the committed sketches. Open point: the committed Mega sketch is the TFT build (D22/D23/D24), while BENCH-WIRING.md lists the control-firmware pins D2/D3/D4/D5/D8, which the shield occupies; pick one and align the other. Next: check each diagram against the real parts before power-up.

## Deepgram STT/TTS voice agent in CRM and local hub (2026-12-17)

D-88: added Deepgram speech-to-text (`nova-3`, auto language detection) and text-to-speech (`aura-2-thalia-en`) voice-agent controls to the shared Ask MineLoop widget ([assistant.js](../crm/frontend/src/lib/assistant.js)), backed by `/api/v1/assistant/stt` and `/api/v1/assistant/tts` on the CRM API ([assistant.py](../crm/backend/app/api/v1/assistant.py)) and `/assistant/stt` and `/assistant/tts` on the local Rust hub ([assistant.rs](../code/hub/src/assistant.rs), [web.rs](../code/hub/src/web.rs)). Mic transcripts now populate the assistant input box (appending to any existing draft, up to `maxLength`) for review or editing before sending, while still triggering TTS replies on send. Keys stay server-side (`DEEPGRAM_API_KEY` in gitignored `.env` / server env; optional `DEEPGRAM_STT_MODEL` and `DEEPGRAM_TTS_MODEL`). Added `media-src 'self' blob: data:` to CRM CSP ([next.config.ts](../crm/frontend/next.config.ts)). `pytest tests/test_assistant.py` (4 passed), `cargo clippy -p mineloop-hub -- -D warnings`, `tsc --noEmit`, and `npm run lint` passed; not yet exercised with a live Deepgram key in a browser. Next: set `DEEPGRAM_API_KEY` in `code/hub/.env` and on the CRM API host, rebuild/restart the hub, and test mic recording + spoken replies on both localhost and the CRM.

## Hidden demo control panels in local hub and CRM (2026-12-17)

D-87: added a hidden right-side demo drawer (`Alt+Shift+D` or 5 rapid clicks on the MineLoop brand mark) to both the local hub dashboard ([demo_panel.js](../code/hub/web/ui/demo_panel.js), `/api/demo` in [web.rs](../code/hub/src/web.rs) and [center.rs](../code/hub/src/center.rs)) and the CRM workspace ([HiddenDemoPanel.tsx](../crm/frontend/src/components/HiddenDemoPanel.tsx), [demoStore.ts](../crm/frontend/src/lib/demoStore.ts)). On the local hub, it toggles Demo vs USB Monitor mode (locked out when real serial ports are attached) and controls station links, Mega weight/E-stop, Uno target/ADC/IR/NTU samples, Pit level/pump/stop, faults, host metrics, and GSM values. In the CRM, it toggles client-side demo mode across Dashboard, Batches, Blocks & QA, Dispatch, and all eight Site hubs views without writing to Postgres or commanding hardware (D-27). `cargo clippy -p mineloop-hub -- -D warnings`, `tsc --noEmit`, and `npm run lint` passed; not yet checked in a live browser. Next: rebuild/restart the local hub and deploy the CRM frontend to verify both drawers interactively.

## Hub views in the CRM sidebar (2026-12-17)

D-86: the CRM sidebar lists the eight hub views under Site hubs (`/hubs`, `/hubs/mega`, `/hubs/uno`, `/hubs/pit`, `/hubs/signals`, `/hubs/firmware`, `/hubs/health`, `/hubs/activity`), drawn with the laptop dashboard's layout and styles ([HubsScreen](../crm/frontend/src/components/hubs/HubsScreen.tsx), [LaptopDashboard](../crm/frontend/src/components/hubs/LaptopDashboard.tsx)). Type check and lint passed; not yet viewed in a browser with real data. Next: deploy, then compare each view side by side with `http://127.0.0.1:5000`.

## Laptop dashboard in the CRM (2026-12-17)

D-85: the hosted CRM [Site hubs](../crm/frontend/src/app/hubs/page.tsx) page now shows everything the laptop dashboard shows (stations, sensor readings, lab NTU, USB ports, serial signals, firmware checks, health trends, activity) in CRM style, from a read-only copy the [status sync](../crm/iot/status_sync.py) sends every 10 s ([contract](../crm/iot/contract/hub_dashboard.schema.json)). Grade limits and controls stay on the laptop. Backend edge tests and agent tests passed and the frontend type-checks; not yet seen on the deployed CRM. Next: deploy the backend and frontend, restart the status sync on the laptop, and check each Site hubs tab against `http://127.0.0.1:5000` with a signed-in site account.

## Hub demo/prod mode (2026-12-17)

D-84: `MINELOOP_HUB_MODE=demo|prod` in `code/hub/.env` ([Demo and prod mode](../code/hub/README.md#demo-and-prod-mode)). Laptop set to `prod`. Demo mode not yet opened in a browser.

## Autostart, NTU edits and Gemini key (2026-12-17)

D-83 adds Edit/Delete for saved Manual NTU samples and a logon task that starts the hub and read-only status sync ([Start at logon](../code/hub/README.md#start-at-logon-windows)). Task registered on the hub laptop; GEMINI_API_KEY set in local gitignored env files only. No tests were run by request. Next: reboot to confirm autostart, try edit/delete on a sample, and add GEMINI_API_KEY to the `mineloop-api` Vercel project (the local Vercel CLI is signed into a different account).

## Phone operator workflow (2026-12-17)

Implemented [Lab, Yard and Dispatch](../crm/README.md#phone-operator-workflow) locally under D-82. Backend, command tests and production frontend build passed. Chrome checks used simulated speech, camera and CRM responses. Before rollout, verify repository visibility, apply migration `0004_operator` in staging and test real phone permissions, Tamil speech, shutter keys, QR scans and display framing. Confirm a source for bag-specific reports. ESP32 recorded alerts remain a hardware follow-up. No production migration or hardware action was performed here.

## Station 2 lab readings (2026-12-17)

[Manual NTU logging](../code/hub/README.md#manual-ntu-in-usb-monitor-mode) is available in local USB monitor mode (D-81). Verified validation, chart updates, restart recovery and responsive layouts using isolated data. The live log remains empty. Next, compare a saved sample with the lab record when a real reading is available.

## CRM Site hubs (2026-12-17)

D-80 adds eight monitoring views. TypeScript, ESLint and mocked navigation passed. Next, verify signed-in site data and laptop links on the hub machine. Station charts use site events across devices. Local-only readings require the laptop dashboard.

## Station sensor readings (2026-12-17)

Verified all station pages offline and exercised sample serial frames in isolation (D-78). Next, compare [station readings](../code/hub/README.md#station-sensor-readings) with the attached boards when available. The local TFT sketch is separate from the standard Mega control firmware.

## Ask MineLoop (2026-12-17)

D-76 adds chat to localhost and signed-in CRM pages. CRM tests and type checking passed. Hub compiled with no Rust tests. Checked the shared panel with simulated replies at mobile and desktop widths. Next, configure GEMINI_API_KEY separately on both servers and verify a non-sensitive question on each.


## CRM layout (2026-12-17)

D-79 removes vertical gutters. Isolated browser checks passed for frame height and sticky navigation. Next, verify the signed-in layout after deployment.

The workspace spans the viewport on tablets and desktops (D-77). Next, check the signed-in dashboard on a wide display after deployment.

## Firmware actions (2026-12-17)

Show code and Upload code are available in local USB monitor mode (D-75). Compile checks passed for the local sketches, including the separately edited Mega sketch. Simulated USB and CLI checks passed. No board was flashed. Next, confirm board wiring and compatibility before any authorized [supervised upload](../code/hub/README.md#supervised-firmware-upload).

## Dashboard readings (2026-12-17)

Verified Overview without Recent readings, live CPU and RAM charts on Health, and empty HX711 and Manual NTU charts on Stations 1 and 2 (D-74). Next, check populated station charts during the authorized bench check.

## Health and station lists (2026-12-17)

Verified the laptop and GSM groups, status filter and simplified component lists on all three station pages (D-73). Next, verify physical readings during the authorized bench check.

## Station component status (2026-12-17)

Each station lists its own components (D-72). Verified offline views in the browser and exercised the renderer with simulator state. Next, compare live board feedback with the component rows during an authorized bench check. Optional hardware is listed for reference only.

## Dashboard header (2026-12-17)

Removed the USB read-only badge (D-71). Next, check the header after restarting the rebuilt hub.

## GSM status (2026-12-17)

Overview supports a confirmed GSM assignment for a generic USB adapter (D-70). Verified the dropdown and Health fields locally and simulated assignment, status and release. No live AT queries or SMS were sent. Next, after operator confirmation, check the actual modem using the [USB monitor instructions](../code/hub/README.md#usb-monitor).

## USB connections (2026-12-17)

Verified that only Overview serves the USB connections section (D-69). Use Overview for port assignments and Signals for traffic. The station view checks below remain pending for live data.

## Station views (2026-12-17)

Verified all three read-only station pages and their filtered Signals links locally (D-68). No fresh station readings were available. Next, check the populated views and operator alerts with simulated telemetry.

## Rust tests removed (2026-12-17)

At the owner's request the hub and GSM unit tests are deleted ([D-66](DECISIONS.md)), with their dev-dependencies and the `cargo test` step in CI; CI still runs `cargo fmt --check` and `cargo clippy`. The hub's `--test-simulator` flag is kept for the CRM agent's end-to-end test. Safety interlocks, pit permits (NodeMCU and Uno backup) and the SMS pre-flight now have no automated checks: verify them by hand on the bench.

## USB overview (2026-12-17)

Verified locally that the read-only overview starts with the station cards (D-67). Next, check the scan error display when a USB scan fails.

## Uno backup for the Station 3 pit node (2026-12-17)

[`code/station3/uno_pit`](../code/station3/README.md#uno-backup--if-the-nodemcu-is-not-working) runs the pit pump relay (D7) and level probe (D2) on an Arduino Uno when the NodeMCU is not working ([D-64](DECISIONS.md)). The hub drives it over USB with `--pit-uno <port>` ([D-65](DECISIONS.md)): the Uno sends a `PIT` frame each second and the hub answers `R` or `S` under the same permit and fault rules as the NodeMCU; the Uno stops the pump after 3 s without an answer. Before the hub answers, it also works in TEST mode (`run` / `stop`, 60 s limit). The sketch compiles for the Uno (6.0 KB) and the hub type-checks (`cargo check`). Not done: nothing has been run on hardware.

## Code split into five parts; Rust hub and GSM tool (2026-12-17)

The board folders are named after the dashboard stations ([D-63](DECISIONS.md)): `code/station1` (Mega), `code/station2` (Uno), `code/station3` (NodeMCU pit node). The dashboard calls the pit Station 3 and lists the stations in order 1, 2, 3. URL routes (`/pit`, `pit/run`) and `/state` keys are unchanged. The breadboard build sheets in `code/diagrams/` were removed at the owner's request; they stay in Git history.

`code/` is now split into [hub](../code/hub/README.md), [station1](../code/station1/README.md) (Mega), [station2](../code/station2/README.md) (Uno), [station3](../code/station3/README.md) (NodeMCU pit node) and [gsm](../code/gsm/README.md) ([D-61](DECISIONS.md), [D-62](DECISIONS.md)). The Python hub is rewritten in Rust (`mineloop-hub`) for the laptop and the Raspberry Pi, with the same pages, `/state` shape, log columns and safety rules; `code/bench/` and `code/send_sms.py` are gone (still in Git history). The GSM tool is the Rust `mineloop-sms`, whose `status` command writes the `modem.json` the hub's health page reads. The CRM agent and sync daemon now call `mineloop-sms`; CI builds and tests the Rust workspace on Linux and Windows. Only the NodeMCU pit node is kept; the ESP32-C6 sketch and the stand-alone laptop page are dropped.

Checked on the laptop: `cargo test` (hub 20, GSM 9), clippy clean, CRM agent tests 46 passed including the end-to-end test against the Rust hub. The Rust hub in USB monitor mode found the Mega on COM14 and the Uno on COM17; COM12 (CH340, GSM) was set to Ignore from the dashboard. Mega, Uno and NodeMCU sketches compile from their new folders. Not yet done: `mineloop-sms status` on the real modem (needs a go-ahead), bench mode with heartbeats, a Pi build and run.

## Commit on main and station cards (2026-12-17)

Work now goes straight to `main` ([D-60](DECISIONS.md)); topic branches and pull requests are used only on request. The Overview station cards in the USB monitor are fixed: a `.tiles a` rule had squeezed each card's name, port, reading and detail onto one line, so they now stack in a card with the name and arrow on top. Checked at desktop and phone widths; hub tests pass. On the bench, Windows sees the Mega (COM14), Uno (COM17) and the GSM modem's CH340 adapter (COM12). The Mega and Uno sent no reports while monitored, so they likely run older sketches: upload `mega_station1` and `uno_station2/uno_grader`. Set COM12 to Ignore after each hub start. Nothing writes the `modem.json` status the Health page reads, so GSM shows Unknown until a modem status reporter is added.

## USB monitoring (2026-12-16)

D-58 supersedes the disconnected launcher below. [USB monitoring](../code/hub/README.md#usb-monitor) lists ports and listens to identifiable devices without transmitting commands. Opening USB can reset a board. No hardware installation or live station verification took place. Next, review the Uno and ESP32-C6 reporting changes, then verify port identification, live reports, removal and watchdog behavior on an isolated bench under supervision.

## Disconnected dashboard (2026-12-16)

D-57 supersedes the practice launch instructions below. Double-clicking the launcher or using `--port none` opens the [disconnected console](../code/hub/README.md#run). Station pages wait for real hardware reports. Firmware checks remain available. Automated simulation runs separately without dashboard pages. Next, verify real reports during supervised commissioning.

## Station pages and firmware review (2026-12-16)

D-56 adds station pages, practice inputs and signal monitoring. [Firmware checks](../code/hub/README.md#run) cover the Mega, Uno and both pit variants. Local compile checks passed with example pit settings. Next, review the site configuration, supervise installation separately and verify actual board responses and interlocks before operation. No hardware was exercised.

## Local dashboard access (2026-12-16)

D-55 opens practice directly with simulated controls. Local bench viewing opens read-only. Operator sign-in still protects bench commands, exports and LAN viewing. Next, verify operator unlock and session expiry on the supervised bench before commissioning.

## Public landing page (2026-12-16)

The CRM's public page (`/`) is redesigned in the team's chosen reference style ([D-59](DECISIONS.md)): sky hero, feature panel, block-product carousel, "Close the Loop" card, bento grid and footer. Illustrations are original SVG; replace them with real bench and yard photos when available (`crm/frontend/src/components/landing/Illustrations.tsx`). Preview figures are marked Sample. Keep the page free of method details until the patent position allows (D-23).

## Laptop Control Center (2026-12-16)

[Practice instructions](../code/hub/README.md) cover the pit, Mega and Uno. Component status flows to the CRM for monitoring only. Practice checks cover simulated faults, reset and a local CRM. The Mega reports raw counts. Physical interlocks, actual flow and position, calibration, live alerts and automated batches remain unverified. Commission each board under supervision before integrated hardware tests. The project owner confirmed patent filing and authorized public integration on 2026-12-16.

## Laptop hub replaces the Raspberry Pi (2026-12-16)

The hub now runs on the bench laptop ([D-53](DECISIONS.md)); diagrams, code, setup steps and CRM text are updated. `code/bench/pi_hub/` is now `code/bench/hub/`, with `start_hub.bat` for Windows, and the CRM agent has `crm/iot/start_agent.bat`. Copy any local `grade_limits.json` and `.csv` logs from the old folder. A hub key minted under another name still works if `MINELOOP_HUB_ID` matches that name. Tested in practice mode only, not with the real boards.

## CRM navigation and login (2026-12-15)

The workspace uses a sidebar on tablets and desktops and bottom navigation on phones. Login pairs a brand panel with the sign-in form. Public signup links are removed. Direct registration remains available at /signup. Check role-specific redirects with a test account before deployment.

## Platform administration (2026-12-15)

The production backend uses CRM_SUPER_ADMIN_ID for a single designated account. Sign in through the web application and open /admin to assign site roles or suspend accounts. Existing-site access requires assignment. Verify signed-in directory access after deployment. Keep account identifiers and credentials out of Git.

## CRM deployment repair (2026-12-15)

Restored hub event, SMS job and site monitoring routes and the Hubs web client. The API serves liveness at `GET /` and `GET /healthz`. Integrated the PR #8 redesign and its site dashboard API. Production uses API_INTERNAL_URL for same-origin API requests. Database credentials are scoped to production. PR #11 deployed from main at df5ff72. Verified the redesigned landing page, API root, /readyz and missing-passport response through both origins. Applied Alembic through 0003_edge_events to an empty public schema, enabled row-level security and revoked direct public, anon and authenticated table privileges on the CRM tables. The hosted database uses the Supabase session pooler. Repeat these protections for new tables. Next, verify authenticated dashboard access with an approved site account.

## Purpose

This page tells a new team member (or an AI agent) where MineLoop stands, what is decided, what is still open, and what to work on next. Read it together with [`AGENTS.md`](../AGENTS.md), which holds the binding repository rules.

> **Patent caution:** A patent application for the core dewatering-and-grading method is being prepared. The repository is **private** ([D-23](DECISIONS.md)), so all code and test data belong here. Do not make it public, or share method details publicly, until the faculty in-charge confirms the patent has been filed.

---

## Status at a Glance

| Area | State | Where |
| :--- | :--- | :--- |
| Concept & process architecture | Defined | [`README.md`](../README.md) |
| Whole-system design (stations, controllers, hub, CRM integration, messages, fail-safes) | Draft, 2026-12-11 | [`docs/SYSTEM-DESIGN.md`](SYSTEM-DESIGN.md) |
| Decision log | Started (D-01 onward) | [`docs/DECISIONS.md`](DECISIONS.md) |
| Bench prototype wiring | Draft — assumptions to confirm. The breadboard build sheets of 2026-12-14 were removed on 2026-12-17 (still in Git history) | [`code/BENCH-WIRING.md`](../code/BENCH-WIRING.md) |
| Bench control programs (hub + 3 station boards) | Hub rewritten in Rust for laptop and Pi, code split into parts on 2026-12-17 ([D-61](DECISIONS.md)); ESP32-C6 node and laptop page dropped. Earlier: Station 2 grader in manual grading mode ([D-24](DECISIONS.md)), laptop dashboard and hub step 1 **committed** and tested in practice mode only; grade limits kept in local config ([D-25](DECISIONS.md)). NodeMCU pit node and its hub panel written 2026-12-11 ([D-29](DECISIONS.md)), not yet run on hardware. Mega wiring updated for a single 4-wire load cell ([D-30](DECISIONS.md)); Mega firmware integrated under D-54, hardware checks pending. 2026-12-14: ESP32-C6 Super Mini pit node with tactile STOP ([D-38](DECISIONS.md), [D-40](DECISIONS.md)) and Uno IR-threshold demo grader ([D-39](DECISIONS.md)) written, not yet run on hardware. | [`code/hub`](../code/hub/README.md), [`code/station2`](../code/station2/README.md), [`code/station1`](../code/station1/README.md), [`code/station3`](../code/station3/README.md) |
| GSM SMS tool (Rust `mineloop-sms`, [D-62](DECISIONS.md)) | Written, offline tests pass; not yet run on the modem | [`code/gsm/`](../code/gsm/README.md) |
| Custom CRM | Production architecture & implementation (`Next.js` + `FastAPI` + `Neon`) | [`crm/README.md`](../crm/README.md) |
| Component inventory | Updated with bench parts and geopolymer consumables | [`components/README.md`](../components/README.md) |
| Evidence & proofs | No `Verified` proofs yet; backlog listed | [`research/README.md`](../research/README.md) |
| Test plan | Draft | [`docs/TEST-PLAN.md`](TEST-PLAN.md) |
| Final reports | Not started | [`report/README.md`](../report/README.md) |

---

## What the Bench Prototype Is

The bench prototype proves the full loop at small scale using parts the team already has:

1. **Station 1 — Dewatering:** sludge is pumped from a pit vessel into a feed vessel, flocculated, and drained through a geotextile bag sitting on load cells.
2. **Station 2 — Grading:** filtrate is graded for turbidity and a servo-driven outlet routes it to Grade A, B or C collection. Until a sensor is available the operator reads a lab nephelometer and enters the value (manual grading mode, [D-24](DECISIONS.md)).
3. **Station 3 — Blocks:** dewatered cake is mixed with quarry dust and a binder, pressed, cured with Grade B water and strength-tested.
4. **Control:** a hub program on the laptop ([D-53](DECISIONS.md)) coordinates three microcontroller boards, logs data, serves a local dashboard and sends SMS alerts. See [D-12](DECISIONS.md) for why the bench uses these boards instead of ESP32 nodes.

Sizes, dosages, thresholds and mix proportions are deliberately **not** recorded here (see [`AGENTS.md`](../AGENTS.md) scale policy). They belong in dated test records under [`research/`](../research/README.md).

---

## Open Decisions

| ID | Question | Owner | Notes |
| :--- | :--- | :--- | :--- |
| O-01 | ~~Make the repository private until the patent filing is confirmed?~~ | Team + faculty in-charge | **Resolved 2026-12-09:** repository made private ([D-23](DECISIONS.md)). |
| O-02 | Target field controller: ESP32 nodes (current target) or keep the bench boards' split? | Hardware lead | Tracked in [D-12](DECISIONS.md). |
| O-03 | Exact model of the turbidity sensor used on the bench | Hardware lead | Needed for [`BENCH-WIRING.md`](../code/BENCH-WIRING.md) and calibration proof. |
| O-04 | Confirm that an Arduino Uno is available alongside the Mega, and a USB-serial adapter with 3.3 V logic for the GSM modem | Hardware lead | Assumed in the wiring draft. |
| O-05 | Does the emergency stop have a spare contact for the software sense line? | Hardware lead | If not, jumper the sense input as described in the wiring draft. |
| O-06 | Block press type available (hydraulic / manual / compression machine) and how press force will be recorded | Materials lead | Affects the press inspection record in the CRM. |
| O-09 | Which computer runs the hub in the field? | Hardware lead | The bench uses a laptop ([D-53](DECISIONS.md)). |
| O-07 | CRM tech stack | Software lead | **Resolved** in [D-22](DECISIONS.md) (`Next.js` + `FastAPI` + `Neon`). |

---

## Next Tasks

1. **Check the GSM modem with `mineloop-sms status`** ([`code/gsm`](../code/gsm/README.md)) once the team gives the go-ahead (it sends AT queries, no SMS): confirm SIM, registration and signal, and that the hub's Health page shows the modem. Fix the adapter's power first if COM12 drops out again. Add a 3 A+ rocker or mushroom e-stop in the pump's 12 V + wire before the demo ([D-40](DECISIONS.md)).
2. **Calibrate the HW-201 IR sensor(s)** against lab-nephelometer samples and test `uno_ir_grader.ino` (A/C with one sensor, A/B/C with two); log the samples used as a `PRF-XXX` entry ([D-39](DECISIONS.md)).
3. **Fit the one-way valve** in the pump-to-feed-jar hose and test with clean water first ([D-41](DECISIONS.md)).
4. **Fix the decision log:** `DECISIONS.md` on `main` lists D-01–D-25, but other files cite D-26–D-37 (CRM and bench decisions from earlier pull requests). Restore those rows from the earlier branches; new rows start at D-38.
5. **Build and test the NodeMCU pit node** (TEST mode, then HUB mode) following [`code/station3`](../code/station3/README.md); record the level-stop and watchdog checks (T-04). If the NodeMCU fails, test the Uno backup `uno_pit` instead: TEST mode first, then hub mode with `--pit-uno` (level stop, 3 s watchdog when the hub stops answering).
6. **Bring up the Rust hub in bench mode with the real Uno and Mega** ([`code/hub`](../code/hub/README.md)): flash the current `uno_grader` and `mega_station1` sketches (the boards sent no frames on 2026-12-17, so they likely run older sketches), set local grade limits, run the quick test and the fail-safe test, and record them (T-03, T-04). Then build and run the hub on a Raspberry Pi.
7. **Write the Station 1 (Mega) program** using the message format in [System Design §5.2](SYSTEM-DESIGN.md#52-hub--station-1-mega--planned); confirm or revise the Mega part of [D-28](DECISIONS.md).
8. **Hub step 2:** batch state machine, weight-based water accounting, SQLite event outbox and SMS alerts ([System Design §6–10](SYSTEM-DESIGN.md#6-batch-lifecycle-on-the-hub)).
9. **Run the calibrations** in [`TEST-PLAN.md`](TEST-PLAN.md) (load cells; turbidity sensor once one is available) and register each as a `PRF-XXX` entry. Record the jar-test and grading results the team already ran.
10. **Cast and test the binder trial cubes** for both product lines and log the results as proofs.
11. **Bring up the CRM IoT link on the bench** ([`crm/iot/README.md`](../crm/iot/README.md#set-it-up-on-the-laptop-bench)): run the backend (laptop or hosted, O-08), mint a hub key, fill `crm/iot/config/hub.env`, run `python3 -m hub_agent doctor`, then `once`, then run `start_agent.bat`. Keep `MINELOOP_SMS_LIVE=false` until the team agrees to a live SMS test.
12. **Hub step 2 writes events to the outbox directly** (`water.credited`, `batch.*`, `weight.sample`) with `hub_agent.outbox.Outbox`, then set `MINELOOP_STEP1_ADAPTER=false`. Match Uno `OUTLET` replies by command order (step 1 leaves the first of two same-second entries unconfirmed).
13. **Review and merge the CRM pull request**; after that the old `feat/crm-production` branch can be deleted (its work is carried over, decisions renumbered D-31–D-34).
14. **Field visits** to M-sand washing plants (redact identities before committing — see [`research/README.md`](../research/README.md)).

---

## How to Work in This Repo

- **GitHub first ([D-22](DECISIONS.md)):** this repository is the source of truth. Pull `main` before you start, commit every change to design, decisions or code in the same session, and update this page's status and next tasks before you stop. Chats and external docs are drafts.
- Pull `main`, edit and commit directly on `main`, keep commits small, and push `main` ([D-60](DECISIONS.md)). Use a branch and pull request only when asked.
- Log every design choice in [`DECISIONS.md`](DECISIONS.md) with a new `D-XX` number; never renumber old entries.
- Put measured numbers only in `research/` with a `PRF-XXX` ID; reports cite those IDs.
- No phone numbers, SIM PINs, Wi-Fi passwords, quarry names or personal contacts in tracked files. Use `.env` (gitignored) and placeholders such as `+91XXXXXXXXXX`.
- Do not run `mineloop-sms` (`code/gsm`) or send serial commands to real hardware without the user's explicit go-ahead.
- After adding or moving Markdown files, check that relative links still resolve.
