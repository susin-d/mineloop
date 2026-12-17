"""Command line: python3 -m hub_agent <command>   (run from crm/iot/)

  doctor        check config, device map, outbox, clock, hub, CRM key and modem
  run           the service loop (start_agent.bat or systemd runs this)
  once          one pass of everything, then print what happened
  status        outbox numbers: pending, acked, last error, SMS ledger
  emit          append one event by hand (for hub step 2 testing or a missed entry)
  simulate      write a clearly marked SIMULATED batch into a separate outbox file
  export        write the whole outbox to CSV (for test records / research/)
  new-stream    archive this outbox and start a fresh stream (only after a CRM 409)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List

from . import __version__, clock, contract, sms, step1_adapter
from .agent import Agent
from .config import AgentConfig, ConfigError, SiteDevices
from .crm_client import CrmClient, Offline, Refused
from .outbox import ContractError, NewEvent, Outbox


def _cfg(args: argparse.Namespace) -> AgentConfig:
    return AgentConfig.load(Path(args.env) if args.env else None)


def cmd_doctor(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    bad = 0

    def line(ok: bool, text: str, warn: bool = False) -> None:
        nonlocal bad
        mark = "OK  " if ok else ("WARN" if warn else "FAIL")
        if not ok and not warn:
            bad += 1
        print(f"[{mark}] {text}")

    print(f"MineLoop hub agent {__version__}, contract {contract.version()}")
    probs = cfg.problems()
    line(not probs, "hub.env settings" + ("" if not probs else ":\n       - " + "\n       - ".join(probs)))
    try:
        devices = SiteDevices.load(cfg.devices_file)
        dprobs = devices.problems(cfg)
        line(not dprobs, f"device map {devices.source.name}"
             + ("" if not dprobs else ":\n       - " + "\n       - ".join(dprobs)), warn=True)
    except (ConfigError, ValueError, TypeError) as exc:
        line(False, f"device map: {exc}")
    try:
        ob = Outbox(cfg.outbox_db, assume_clock_synced=cfg.assume_clock_synced)
        st = ob.stats()
        line(True, f"outbox {st['file']}: {st['pending']} pending, acked {st['acked_seq']}/"
                   f"{st['max_seq']}, stream {st['stream_id'][:8]}")
        if st["last_push_error"]:
            line(False, f"last CRM refusal: {st['last_push_error']}", warn=True)
        ob.close()
    except Exception as exc:  # noqa: BLE001
        line(False, f"outbox {cfg.outbox_db}: {exc}")
    synced = clock.clock_synced(cfg.assume_clock_synced)
    line(synced, "clock synchronised (NTP)" if synced else
         "clock NOT synchronised: events are flagged clock_synced=false (fine offline)", warn=True)
    hub = step1_adapter.fetch_hub_state(cfg.hub_url)
    line(hub is not None, f"hub {cfg.hub_url}/state " + ("answers" if hub else "not answering "
         "(start code/hub with start_hub.bat or mineloop-hub; the agent keeps working without it)"),
         warn=True)
    if not probs:
        try:
            CrmClient(cfg.crm_url, cfg.device_key, timeout_s=10).sms_jobs(claim=False, limit=1)
            line(True, f"CRM {cfg.crm_url} reachable and the hub key is accepted")
        except Refused as exc:
            line(False, f"CRM refused the key: {exc}")
        except Offline as exc:
            line(False, f"CRM not reachable now ({exc}); events will wait in the outbox", warn=True)
    if cfg.sms_live:
        line(sms.sms_binary() is not None, "mineloop-sms built (code/gsm, needed for live SMS)")
        line(sms.modem_port_present(cfg.sms_port), f"modem port {cfg.sms_port} is connected")
    else:
        line(True, "SMS dry-run (MINELOOP_SMS_LIVE=false): jobs are shown, never sent")
    return 1 if bad else 0


def cmd_run(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    probs = cfg.problems()
    if probs:
        print("Refusing to start; fix hub.env first:\n - " + "\n - ".join(probs), file=sys.stderr)
        return 2
    Agent(cfg).run_forever()
    return 0


def cmd_once(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    probs = cfg.problems()
    if probs:
        print("Fix hub.env first:\n - " + "\n - ".join(probs), file=sys.stderr)
        return 2
    agent = Agent(cfg)
    print(json.dumps(agent.once(), indent=2, default=str))
    print(json.dumps(agent.outbox.stats(), indent=2, default=str))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    ob = Outbox(Path(args.db) if args.db else cfg.outbox_db)
    print(json.dumps(ob.stats(), indent=2, default=str))
    return 0


def cmd_emit(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    ob = Outbox(Path(args.db) if args.db else cfg.outbox_db,
                assume_clock_synced=cfg.assume_clock_synced)
    try:
        seq = ob.append(args.type, json.loads(args.data), args.batch)
    except (ContractError, json.JSONDecodeError) as exc:
        print(f"Not appended: {exc}", file=sys.stderr)
        return 2
    print(f"appended seq {seq}")
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    db = Path(args.db).resolve()
    if db == Path(cfg.outbox_db).resolve():
        print("simulate writes to a SEPARATE outbox file so simulated data can never reach the "
              "CRM by accident through the service. Give --db another path.", file=sys.stderr)
        return 2
    ob = Outbox(db, assume_clock_synced=True)
    site = cfg.site_id or "SIM"
    day = datetime.now().astimezone()
    batch = f"BT-{site}-{day:%y%m%d}-9{int(time.time()) % 100:02d}"  # 9xx = simulated series
    t = [(day + timedelta(minutes=m)).isoformat(timespec="seconds") for m in range(0, 40)]
    sim = {"simulated": True}
    evs: List[NewEvent] = [
        NewEvent("hub.status", {"agent_version": __version__, "mode": "bench", "nodes": [
            {"node_id": "pit", "kind": "pit", "board": "NodeMCU", "link": "ok"},
            {"node_id": "st2", "kind": "station2", "board": "Uno", "link": "ok"}], **sim},
            None, t[0]),
        NewEvent("batch.started", {"operator": "SIMULATED", **sim}, batch, t[1]),
        NewEvent("pump.changed", {"state": "run", "reason": "operator", **sim}, None, t[1]),
        NewEvent("pump.changed", {"state": "stop", "reason": "level_full", **sim}, None, t[3]),
        NewEvent("batch.dosed", {"product": "SIMULATED", "dose": "SIMULATED", **sim}, batch, t[4]),
        NewEvent("batch.bag_filled", {**sim}, batch, t[5]),
    ]
    for i, grade in enumerate(["C", "B", "A", "A", "B"]):
        m = 6 + i * 5
        evs += [
            NewEvent("weight.sample", {"grams": 1000.0 - i * 100, **sim}, batch, t[m]),
            NewEvent("water.graded", {"grade": grade, "source": "manual", "ntu": None,
                                      "outlet_confirmed": True, **sim}, batch, t[m]),
            NewEvent("water.credited", {"grade": grade, "litres": 0.1, **sim}, batch, t[m + 2]),
        ]
    evs += [
        NewEvent("batch.ready", {"drain_s": 1800, **sim}, batch, t[33]),
        NewEvent("batch.closed", {"end_reason": "ready", **sim}, batch, t[34]),
    ]
    seqs = ob.append_many(evs)
    print(f"SIMULATED batch {batch}: {len(seqs)} events in {db}.\n"
          "Values are placeholders, not measurements; every event carries simulated=true.\n"
          f"Push to a TEST CRM only:  MINELOOP_OUTBOX_DB={db} python3 -m hub_agent once")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    ob = Outbox(Path(args.db) if args.db else cfg.outbox_db)
    n = ob.export_csv(Path(args.csv))
    print(f"wrote {n} events to {args.csv}")
    return 0


def cmd_new_stream(args: argparse.Namespace) -> int:
    cfg = _cfg(args)
    db = Path(cfg.outbox_db)
    if not db.exists():
        print("No outbox yet; nothing to do.")
        return 0
    if not args.yes:
        print("Stop the agent first (Ctrl+C in its window, or stop the Linux service), then run "
              "again with --yes. Use this only after the CRM answered 409 (seq conflict).")
        return 2
    ob = Outbox(db)
    pending = ob.stats()["pending"]
    ob.close()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db) + suffix)
        if p.exists():
            p.rename(Path(str(db) + f".archived-{stamp}{suffix}"))
    fresh = Outbox(db)
    print(f"New stream {fresh.stream_id}. The old outbox is kept as {db}.archived-{stamp}; "
          f"{pending} unsent event(s) stay there (export them with --db for the records).")
    return 0


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="hub_agent", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", help="path to hub.env (default crm/iot/config/hub.env)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    sub.add_parser("run").set_defaults(fn=cmd_run)
    sub.add_parser("once").set_defaults(fn=cmd_once)
    p = sub.add_parser("status")
    p.add_argument("--db")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("emit")
    p.add_argument("type")
    p.add_argument("--data", default="{}")
    p.add_argument("--batch")
    p.add_argument("--db")
    p.set_defaults(fn=cmd_emit)
    p = sub.add_parser("simulate")
    p.add_argument("--db", required=True)
    p.set_defaults(fn=cmd_simulate)
    p = sub.add_parser("export")
    p.add_argument("--csv", required=True)
    p.add_argument("--db")
    p.set_defaults(fn=cmd_export)
    p = sub.add_parser("new-stream")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_new_stream)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
