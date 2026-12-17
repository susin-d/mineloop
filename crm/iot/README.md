# MineLoop CRM — IoT Part (site hub ↔ CRM)

[← CRM](../README.md) · [Backend](../backend/) · [Frontend](../frontend/) · [System Design §10](../../docs/SYSTEM-DESIGN.md#10-crm-integration) · [Hub](../../code/hub/README.md)

---

## What this part does

The CRM has three separate parts ([D-35](../../docs/DECISIONS.md)):

| Part | Folder | Runs on | Job |
| :--- | :--- | :--- | :--- |
| Frontend | [`crm/frontend/`](../frontend/) | Web host | Screens for operators, QA, dispatch; public QR passport; read-only **Site hubs** page |
| Backend | [`crm/backend/`](../backend/) | Cloud (FastAPI + Neon Postgres) | Records, release gate, passports, the hub endpoints `POST /api/v1/edge/events` and `GET /api/v1/edge/sms-jobs` |
| **IoT** | **`crm/iot/`** (this folder) | **The hub laptop on site** | **Keeps every hub event in a local outbox, sends it to the backend when the internet is up, fetches SMS jobs for the GSM modem, and reports which station boards are connected** |

The IoT part is the only piece of the CRM that runs on site. It talks to the backend only through the event contract in [`contract/hub_events.schema.json`](contract/hub_events.schema.json). The backend's tests and this folder's tests both read that file, so the two sides cannot drift apart without a test failing.

```mermaid
flowchart LR
    subgraph SITE["On site (works with no internet)"]
        NODES["Station boards<br/>Uno · NodeMCU · Mega"] <--> HUB["Hub program<br/>code/hub"]
        HUB -->|"CSV logs + GET /state<br/>(read only)"| AGENT["Hub agent<br/>crm/iot/hub_agent"]
        AGENT --> OUTBOX[("outbox.db<br/>SQLite on the hub")]
        AGENT -->|"AT commands"| MODEM["GSM modem"]
    end
    OUTBOX -->|"HTTPS POST /edge/events<br/>when online"| API["CRM backend"]
    API -->|"GET /edge/sms-jobs<br/>(messages, never commands)"| AGENT
    API --> UI["CRM frontend<br/>Site hubs page"]
```

## Safety rules this part keeps

1. **The CRM never controls hardware** ([D-27](../../docs/DECISIONS.md)). The agent has no code path that moves an outlet or runs a pump. It only *reads* what the hub writes. If the agent stops or crashes, the hub and all station boards carry on exactly as before.
2. **Nothing is lost offline** ([D-26](../../docs/DECISIONS.md)). Every event goes into `outbox.db` first (SQLite, `synchronous=FULL`, so a power cut does not lose it). Events are never edited or deleted, even after sending; database triggers block that.
3. **Nothing is counted twice.** Each event has a UUID; the backend stores each one once. A resend after a lost reply is harmless.
4. **No live SMS without a go-ahead** ([`AGENTS.md`](../../AGENTS.md)). `MINELOOP_SMS_LIVE=false` is the default: SMS jobs are shown in the log and left untouched. A job that was already sent is never sent again; a send whose result is uncertain is not retried.
5. **No phone numbers on the hub's disk or logs** ([System Design §10.7](../../docs/SYSTEM-DESIGN.md#107-security-and-privacy)). The ledger stores job IDs only; `mineloop-sms` masks the number in its own output, that output is captured, and the log shows `+**********0001`.
6. **No secrets in the repo.** The hub key lives in `config/hub.env` (gitignored, `chmod 600`). The site is a short code, never a quarry name.

## How the hub and the CRM stay in step

- **Stream and seq.** The outbox file has one random `stream_id`. Each event gets the next `seq` (1, 2, 3 … no gaps). A new laptop or outbox file means a new stream, so numbering can restart safely.
- **Ack.** The backend replies with `acked_seq` — the highest number it holds with nothing missing below it — and lists any missing ranges. The agent marks `1…acked_seq` as sent and resends the rest. If the backend ever reports *less* than before (for example, its database was restored from a backup), the agent simply sends the missing events again.
- **Bad data does not block.** If an event's data does not match the contract, the backend stores it as *quarantined* (visible on the Site hubs page) and still counts its number, so later events keep flowing.
- **Refusals stop and wait.** A wrong key, site code or hub name gets a clear 4xx reason. The agent pauses pushing for 10 minutes, shows the reason in `status` and `doctor`, and keeps all events.

## Event types (contract 1.0)

| Event | Written when | What the CRM does with it |
| :--- | :--- | :--- |
| `water.graded` | Operator enters a reading (manual grading, [D-24](../../docs/DECISIONS.md)) or, later, the sensor grades | Grading row on the batch; *Degraded* if the outlet did not confirm |
| `water.credited` | Hub step 2 credits litres to a grade | Summed per batch → passport water recovery |
| `batch.started` · `batch.dosed` · `batch.bag_filled` · `batch.ready` · `batch.closed` | Hub step 2 batch steps | Builds the batch record and status |
| `weight.sample` | Hub step 2, about once a minute | Weight curve (`/batches/{id}/weight-curve`) |
| `pump.changed` | Pit pump run / stop and why | Kept as pump history |
| `fault` · `fault.cleared` | A link is lost or back, fill timeout, e-stop… | Fail-safe count on the batch; open faults on the Site hubs page. No CRM SMS: the hub already alerted on site |
| `sms.status` | The modem sent (or failed) a CRM SMS job | Updates the job and the order's SMS status |
| `hub.status` | Every 5 min and whenever a link changes | Read-only device registry ([D-37](../../docs/DECISIONS.md)) |
| Dashboard copy (`PUT /edge/dashboard`, not an event) | Every 10 s from `status_sync.py` | Latest laptop dashboard view for CRM Site hubs, kept as one copy per hub ([D-85](../../docs/DECISIONS.md), [contract](contract/hub_dashboard.schema.json)) |

Field details, required fields and allowed values: [`contract/hub_events.schema.json`](contract/hub_events.schema.json). **To add or change an event, edit the contract first**, then the backend model in `crm/backend/app/schemas/edge.py`; both test suites check the match.

## What works today with hub step 1

Hub step 1 (the Rust hub, [`code/hub`](../../code/hub/README.md)) does not know about the CRM. The agent's **step-1 adapter** reads what it already writes:

| Hub writes | Agent sends |
| :--- | :--- |
| `grading_log.csv` row | `water.graded` (manual source). Waits up to 5 s for the Uno's `OUTLET` reply via `GET /state`; if it never comes, sends `outlet_confirmed: false`. A batch name typed on the dashboard is used as `batch_id` only if it looks like `BT-SITE-YYMMDD-NN`; otherwise it is kept as a label. |
| `pit_log.csv` row | `pump.changed`; a fill timeout also becomes `fault FILL_TIMEOUT`, cleared at the next pump run |
| `GET /state` link flags | `fault` / `fault.cleared` for `ST2_LINK_LOST`, `PIT_LINK_LOST`, and `HUB_UNREACHABLE` if the hub program stops |

Batch steps, litres per grade and weight samples start flowing when hub step 2 writes them to the outbox itself (`from hub_agent.outbox import Outbox; Outbox(path).append("water.credited", {...}, batch_id)`). Then set `MINELOOP_STEP1_ADAPTER=false`.

> Hub step 1 matches each `OUTLET` reply only against the newest unconfirmed entry, so two readings entered within the same second leave the first one unconfirmed. Enter readings one at a time; hub step 2 should match replies by command order instead.

## Set it up on the laptop (bench)

You need: this repository on the laptop, hub step 1 already working ([hub README](../../code/hub/README.md)), and someone with **OrgAdmin** access to the CRM. Commands are for Windows; on Linux use `python3` in place of `py`.

1. **Get a hub key.** In the CRM go to *Settings → Site Hubs*, type a hub name such as `laptop-bench`, press *Mint Key* and copy the key (shown once).
2. **Make the config.** Double-click `crm/iot/start_agent.bat`. The first run creates `config/hub.env` and `config/site_devices.json` and opens `hub.env`. Set `MINELOOP_CRM_URL`, `MINELOOP_EDGE_DEVICE_KEY` (the key), `MINELOOP_SITE_ID` (the site code shown in the CRM) and `MINELOOP_HUB_ID` (exactly the hub name from step 1). Leave `MINELOOP_SMS_LIVE=false`. In `site_devices.json`, set the same site and hub id and mark boards that are not connected as `"enabled": false`.
3. **Check it.** In a terminal in `crm/iot`:
   ```powershell
   py -m hub_agent doctor
   ```
   Every line should be `OK` or an explained `WARN`. `FAIL` lines say what to fix.
4. **Try one pass by hand.** Enter one reading on the hub dashboard, then:
   ```powershell
   py -m hub_agent once
   ```
   Open *Site hubs* in the CRM: the hub should be *Online*, its boards listed, and the reading under *Received events*.
5. **Run it.** Double-click `start_agent.bat` and leave the window open (`Ctrl+C` stops it). On Linux, `bash install_agent.sh` installs it as a service.

**Testing with a CRM on the same laptop:** run the backend there, set `MINELOOP_CRM_URL=http://localhost:8000` and `MINELOOP_ALLOW_HTTP=true`. Plain HTTP is accepted only in `bench` mode or for `localhost`; the field always uses HTTPS.

**SMS port:** set `MINELOOP_SMS_PORT` to the USB-serial adapter's COM port. It is used only when live SMS is on, and needs `mineloop-sms` built (`cargo build --release -p mineloop-gsm` in `code/`) or `MINELOOP_SMS_BIN`.

## Commands

Run from `crm/iot/`:

| Command | Use |
| :--- | :--- |
| `python3 -m hub_agent doctor` | Checks hub.env, device map, outbox, clock (NTP), hub, CRM key and modem |
| `python3 -m hub_agent once` | One full pass, prints the result |
| `python3 -m hub_agent run` | The service loop (`start_agent.bat` or systemd runs this) |
| `python3 -m hub_agent status` | Pending events, acked number, last refusal, SMS ledger counts |
| `python3 -m hub_agent emit TYPE --data '{...}' [--batch BT-…]` | Add one event by hand; it is checked against the contract first |
| `python3 -m hub_agent export --csv out.csv` | Whole outbox as CSV, for a test record under `research/` |
| `python3 -m hub_agent simulate --db /tmp/sim.db` | A clearly marked **simulated** batch in a *separate* file, for demos against a **test** CRM only. Values are placeholders and every event carries `simulated: true` |
| `python3 -m hub_agent new-stream --yes` | Only after the CRM answers 409 (seq conflict): archives the outbox and starts a new stream |

## Files

| Path | What it is |
| :--- | :--- |
| [`contract/hub_events.schema.json`](contract/hub_events.schema.json) | The event contract shared with the backend |
| [`hub_agent/outbox.py`](hub_agent/outbox.py) | Append-only SQLite outbox, gap-free seq, SMS ledger |
| [`hub_agent/agent.py`](hub_agent/agent.py) | The loop: read hub, push, SMS, status, back-off |
| [`hub_agent/step1_adapter.py`](hub_agent/step1_adapter.py) | Hub step 1 CSV logs and `/state` → events |
| [`hub_agent/status.py`](hub_agent/status.py) | `hub.status` and link faults |
| [`hub_agent/sms.py`](hub_agent/sms.py) | SMS jobs → `mineloop-sms send` (exit codes 0 sent, 3 rejected, 4 uncertain), dry-run default, modem lock, masking |
| [`hub_agent/crm_client.py`](hub_agent/crm_client.py) | HTTPS client; *offline* vs *refused* |
| [`hub_agent/contract.py`](hub_agent/contract.py) · [`config.py`](hub_agent/config.py) · [`clock.py`](hub_agent/clock.py) | Contract checks, settings, time and NTP flag |
| [`config/hub.env.example`](config/hub.env.example) | Settings template (copy to `hub.env`, never commit it) |
| [`config/site_devices.example.json`](config/site_devices.example.json) | Which boards this site has, their firmware source and local config files |
| [`start_agent.bat`](start_agent.bat) | Windows starter: creates the config files, runs `doctor`, then the loop |
| [`config/mineloop-hub-agent.service`](config/mineloop-hub-agent.service) · [`install_agent.sh`](install_agent.sh) | Linux only: systemd service and installer |
| [`tests/`](tests/) | Tests, including an end-to-end run: hub step 1 (practice mode) → agent → real backend |

Needs Python 3.9 or newer and nothing else; live SMS also needs `pyserial` (`py -m pip install pyserial`). Run the tests with `python3 -m pytest crm/iot/tests`.

## Troubleshooting

| You see | Cause | Fix |
| :--- | :--- | :--- |
| `REFUSED … HTTP 401` | Key wrong, revoked or mistyped | Mint a new key; update `MINELOOP_EDGE_DEVICE_KEY` |
| `REFUSED … MINELOOP_SITE_ID` or `MINELOOP_HUB_ID` | hub.env names do not match the key | Copy the site code and hub name exactly as shown in the CRM |
| `REFUSED … HTTP 409 seq` | The outbox was restored from an old copy | Stop the agent, `python3 -m hub_agent new-stream --yes`, start it again |
| `offline … retry in N s` | No internet or CRM down | Nothing to do; events wait. `status` shows how many |
| Events show `(clock?)` in the CRM | The laptop could not confirm network time when they were written | Normal offline, or if the Windows Time service is stopped; `uptime_s` allows correction later |
| Quarantined events on Site hubs | Data did not match the contract (usually a hub bug) | Read the reason shown; fix the program that wrote the event |
| `[sms dry-run] would send …` | Live SMS is off (the safe default) | Turn on only with the team's explicit go-ahead |

## Not done yet

- Hub step 2 writing batch, litres and weight events directly (System Design §6–9).
- Verify Mega link faults against a physical disconnect. The laptop exposes Mega feedback in `/state`.
- Boards reporting their own firmware version (today `firmware` is a hash of the source file in this checkout).
- Using the hub's own SMS alerts (faults, cake ready) through the same modem lock.
