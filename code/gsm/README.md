# GSM — Neoway M590 modem

[← Code](../README.md) · [Bench wiring](../BENCH-WIRING.md#neoway-m590e-gsm-modem) · [Hub](../hub/README.md)

Rust crate `mineloop-gsm` with the `mineloop-sms` command ([D-62](../../docs/DECISIONS.md)). It replaces the former `code/send_sms.py` and keeps its checks: `AT`, then `ATI`, `AT+CPIN?`, `AT+CSQ`, `AT+CREG?`, `AT+COPS?`, `AT+CSCA?`, `AT+CMGF?`, `AT+CSCS?`, `AT+CSMP?`, `AT+CSMS?`. It stops if the SIM is not ready, the modem is not registered (home or roaming) or mobile-originated SMS is unavailable. Text must fit one GSM 03.38 message (160 septets). `+CMGS` followed by `OK` means the modem accepted the message, not that it was delivered.

The modem connects through a USB-serial adapter (CH340 on the bench). Power the modem from its own supply that can deliver about 2 A peaks, with grounds joined.

## Build and use

From `code/`:

```sh
cargo build --release -p mineloop-gsm
target/release/mineloop-sms send --port COM12 --to +91XXXXXXXXXX --message "Test"
target/release/mineloop-sms status --port COM12 --out modem.json
```

Defaults come from `MINELOOP_SMS_PORT`, `MINELOOP_SMS_BAUD` (9600) and `MINELOOP_SMS_TO`, read from the environment or a `.env` file in the working directory or a parent. Keep numbers in `.env` only, never in Git.

`status` sends only `AT`, `AT+CPIN?`, `AT+CSQ` and `AT+CREG?` and writes `{at, connected, sim_ready, registered, signal}`; the hub shows this on its Health page. `--every <seconds>` repeats it.

| Exit code | Meaning |
| --- | --- |
| 0 | Sent, or status written |
| 1 | Failed (port, SIM, network or modem refusal) |
| 3 | Rejected before sending: bad number or text |
| 4 | Outcome uncertain after the text went out: check before any retry |
| 5 | Modem busy: another program holds the modem lock |

Phone numbers are masked in the log (`+********0001`). One program uses the modem at a time through the lock file in `MINELOOP_MODEM_LOCK` (default `<temp>/mineloop-modem.lock`), shared with the CRM agent.

Sending to the real modem needs the team's explicit go-ahead (AGENTS.md). Unit tests use a scripted fake modem: `cargo test -p mineloop-gsm`.
