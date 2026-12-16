"""The agent loop: read hub logs, push the outbox, fetch SMS jobs, report status.

Timing (all from hub.env): logs every 2 s; push every MINELOOP_PUSH_INTERVAL_S
(sooner when there is new work); SMS every MINELOOP_SMS_POLL_S; hub.status every
MINELOOP_STATUS_INTERVAL_S or whenever a node link changes.

Offline -> exponential back-off with jitter, up to 5 minutes; nothing is lost.
Refused (4xx) -> stop pushing for 10 minutes and show the reason in `status`;
events stay in the outbox until the config is fixed.
"""

from __future__ import annotations

import json
import random
import signal
import time
from typing import Any, Callable, Dict, Optional

from . import clock, sms, status, step1_adapter
from .config import AgentConfig, SiteDevices
from .crm_client import CrmClient, Offline, Refused
from .outbox import NewEvent, Outbox

LOG_TICK_S = 2.0
MAX_BACKOFF_S = 300.0
REFUSED_PAUSE_S = 600.0
PUSH_CHUNK = 100
MAX_CHUNKS_PER_PUSH = 20


class Agent:
    def __init__(self, cfg: AgentConfig, *, outbox: Optional[Outbox] = None,
                 client: Optional[CrmClient] = None, devices: Optional[SiteDevices] = None,
                 sender: Optional[sms.Sender] = None,
                 log: Callable[[str], None] = lambda m: print(m, flush=True)) -> None:
        self.cfg = cfg
        self.outbox = outbox or Outbox(cfg.outbox_db, assume_clock_synced=cfg.assume_clock_synced)
        self.client = client or CrmClient(cfg.crm_url, cfg.device_key)
        self.devices = devices or SiteDevices.load(cfg.devices_file)
        self.sender = sender
        self.log = log
        self._stop = False
        self._backoff = cfg.push_interval_s
        self._paused_until = 0.0
        self._next = {"push": 0.0, "sms": 0.0, "status": 0.0}

    # --------------------------------------------------------------- pieces
    def read_hub(self) -> Dict[str, Any]:
        """Adapter + link faults. Safe to call often; never talks to the CRM."""
        hub_state = step1_adapter.fetch_hub_state(self.cfg.hub_url)
        if hub_state and hub_state.get("practice") and self.cfg.hub_log_dir.name != "practice":
            # Never silently project simulated telemetry into a live site.
            hub_state = None
        if hub_state and "components" in hub_state:
            stats = self.outbox.stats()
            sync = dict(at=time.time(), pending=stats["pending"], last=stats["last_push_ok"],
                        error=bool(stats["last_push_error"]) or self._backoff > self.cfg.push_interval_s,
                        sms=stats["sms_ledger"], live=self.cfg.sms_live)
            try:
                path = self.cfg.hub_log_dir / "sync.json"
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(sync))
                tmp.replace(path)
            except OSError:
                self.log("Local sync summary unavailable")
            fault = hub_state.get("fault") or ""
            previous = self.outbox.get_meta("control_fault") or ""
            if fault != previous:
                if fault:
                    event = NewEvent("fault", {"code": "CONTROL_LOCK", "node": "hub",
                                               "response": fault[:120]})
                else:
                    event = NewEvent("fault.cleared", {"code": "CONTROL_LOCK", "operator": "local reset"})
                self.outbox.append_many([event], meta={"control_fault": fault})
                self._next["status"] = 0
        counts: Dict[str, Any] = {}
        if self.cfg.step1_adapter:
            counts = step1_adapter.poll(self.outbox, self.cfg.hub_log_dir, hub_state)
        faults = status.link_fault_events(self.outbox, self.devices, hub_state)
        if faults:
            self.outbox.append_many(faults)
            for f in faults:
                self.log(f"[link] {f.type} {f.data['code']}")
            self._next["status"] = 0.0  # report the new node picture promptly
        counts["link_events"] = len(faults)
        counts["_hub_state"] = hub_state
        return counts

    def report_status(self, hub_state: Optional[Dict[str, Any]]) -> None:
        ev = status.hub_status_event(self.cfg, self.devices, self.outbox, hub_state)
        self.outbox.append_many([ev])

    def push(self) -> Dict[str, Any]:
        """Send unsent events in order until done. Raises Offline / Refused."""
        total = {"sent": 0, "duplicates": 0, "quarantined": 0, "acked_seq": self.outbox.acked_seq()}
        for _ in range(MAX_CHUNKS_PER_PUSH):
            batch = self.outbox.unsent(PUSH_CHUNK)
            if not batch:
                break
            stream = self.outbox.stream_id
            before = self.outbox.acked_seq()
            reply = self.client.push_events(
                [e.envelope(stream, self.cfg.site_id, self.cfg.hub_id) for e in batch])
            acked = int(reply["acked_seq"])
            self.outbox.set_acked(acked)
            total.update(acked_seq=acked)
            total["sent"] += int(reply.get("stored", 0))
            total["duplicates"] += int(reply.get("duplicates", 0))
            total["quarantined"] += int(reply.get("quarantined", 0))
            if reply.get("quarantined"):
                self.log(f"[push] CRM quarantined {reply['quarantined']} event(s); see the CRM "
                         "hub page (data did not match the contract).")
            if reply.get("unknown_types"):
                self.log(f"[push] CRM does not know {reply['unknown_types']} yet (kept as stored).")
            if acked <= before and acked < batch[-1].seq:
                # No progress: the CRM is missing something below this chunk. The next
                # round resends from acked+1; stop here to avoid a tight loop.
                self.log(f"[push] CRM reports gaps {reply.get('gaps')}; resending from {acked + 1}.")
                break
        if total["sent"] or total["duplicates"]:
            self.outbox.set_meta(last_push_ok=clock.now_iso(), last_push_error=None)
        return total

    def sms_pass(self) -> Dict[str, Any]:
        return sms.process_jobs(self.cfg, self.outbox, self.client, self.sender, self.log)

    # ----------------------------------------------------------------- loop
    def once(self) -> Dict[str, Any]:
        """One pass of everything (for `once`, tests and cron)."""
        res: Dict[str, Any] = {}
        hub = self.read_hub()
        hub_state = hub.pop("_hub_state")
        res["hub"] = hub
        self.report_status(hub_state)
        try:
            res["sms"] = self.sms_pass()
            res["push"] = self.push()
        except Offline as exc:
            res["offline"] = str(exc)
        except Refused as exc:
            res["refused"] = {"status": exc.status, "detail": exc.detail}
            self.outbox.set_meta(last_push_error={"at": clock.now_iso(), "status": exc.status,
                                                  "detail": exc.detail})
        return res

    def stop(self, *_: Any) -> None:
        self._stop = True

    def run_forever(self) -> None:
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        self.log(f"[agent] site {self.cfg.site_id} hub {self.cfg.hub_id} -> {self.cfg.crm_url} "
                 f"| stream {self.outbox.stream_id} | SMS {'LIVE' if self.cfg.sms_live else 'dry-run'}")
        while not self._stop:
            now = time.monotonic()
            try:
                hub = self.read_hub()
            except Exception as exc:  # noqa: BLE001 - never let a log hiccup kill the agent
                self.log(f"[hub] read error: {exc}")
                hub = {"_hub_state": None}
            hub_state = hub.pop("_hub_state", None)
            new_work = any(v for k, v in hub.items() if isinstance(v, int))
            if now >= self._next["status"]:
                self.report_status(hub_state)
                self._next["status"] = now + self.cfg.status_interval_s
                new_work = True
            if now >= self._paused_until:
                if now >= self._next["sms"]:
                    self._guarded(self.sms_pass, "sms")
                    self._next["sms"] = now + self.cfg.sms_poll_s
                    new_work = True
                if now >= self._next["push"] or (new_work and self._backoff <= self.cfg.push_interval_s):
                    ok = self._guarded(self.push, "push")
                    if ok:
                        self._backoff = self.cfg.push_interval_s
                    self._next["push"] = now + self._backoff
            self._sleep(LOG_TICK_S)
        self.log("[agent] stopped")
        self.outbox.close()

    def _guarded(self, fn: Callable[[], Dict[str, Any]], what: str) -> bool:
        try:
            res = fn()
            if what == "push" and res.get("sent"):
                self.log(f"[push] stored {res['sent']}, acked up to {res['acked_seq']}")
            return True
        except Offline as exc:
            self._backoff = min(MAX_BACKOFF_S, self._backoff * 2) * random.uniform(0.8, 1.2)
            self.log(f"[{what}] offline ({exc}); retry in {self._backoff:.0f} s. "
                     f"{self.outbox.stats()['pending']} event(s) waiting.")
            self._next["push"] = time.monotonic() + self._backoff
            return False
        except Refused as exc:
            self._paused_until = time.monotonic() + REFUSED_PAUSE_S
            self.outbox.set_meta(last_push_error={"at": clock.now_iso(), "status": exc.status,
                                                  "detail": exc.detail})
            self.log(f"[{what}] REFUSED by the CRM: {exc}. Fix hub.env; pausing "
                     f"{REFUSED_PAUSE_S / 60:.0f} min. Nothing is lost.")
            return False

    def _sleep(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while not self._stop and time.monotonic() < end:
            time.sleep(0.2)
