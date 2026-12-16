"""Agent behaviour against a small fake CRM (no network, no backend install needed)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import parse_qs, urlparse

import pytest
from hub_agent.agent import Agent
from hub_agent.config import CONFIG_DIR, AgentConfig, SiteDevices
from hub_agent.crm_client import CrmClient, Offline, Refused

KEY = "ml_edge_test"


class FakeCrm:
    def __init__(self) -> None:
        self.events: Dict[int, Dict[str, Any]] = {}
        self.ids: set = set()
        self.refuse: int | None = None
        self.jobs: List[Dict[str, Any]] = []
        self.claims = 0
        self.requests: List[Dict[str, Any]] = []
        handler = self._handler()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def acked(self) -> int:
        n = 0
        while n + 1 in self.events:
            n += 1
        return n

    def _handler(self):
        crm = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # quiet
                pass

            def _reply(self, code: int, body: Any) -> None:
                raw = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                crm.requests.append({"path": self.path, "body": body})
                if self.headers.get("X-Device-Key") != KEY:
                    return self._reply(401, {"detail": "bad key"})
                if crm.refuse:
                    return self._reply(crm.refuse, {"detail": "hub_id mismatch: fix MINELOOP_HUB_ID"})
                stored = dup = 0
                for e in body["events"]:
                    if e["event_id"] in crm.ids:
                        dup += 1
                        continue
                    crm.ids.add(e["event_id"])
                    crm.events[e["seq"]] = e
                    stored += 1
                self._reply(200, {"stream_id": body["events"][0]["stream_id"],
                                  "acked_seq": crm.acked(), "max_seq": max(crm.events),
                                  "stored": stored, "duplicates": dup, "quarantined": 0,
                                  "unknown_types": [], "gaps": []})

            def do_GET(self):
                q = parse_qs(urlparse(self.path).query)
                claim = q.get("claim", ["true"])[0] == "true"
                out = []
                for j in crm.jobs:
                    if j["state"] == "pending":
                        if claim:
                            j["state"] = "claimed"
                            crm.claims += 1
                        out.append({"id": j["id"], "to": j["to"], "text": j["text"],
                                    "category": "dispatch", "attempt": 1,
                                    "lease_expires_at": None})
                self._reply(200, out)

        return H

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def crm():
    c = FakeCrm()
    yield c
    c.close()


def _agent(cfg: AgentConfig, crm: FakeCrm, **kw) -> Agent:
    cfg.crm_url = crm.url
    cfg.device_key = KEY
    return Agent(cfg, client=CrmClient(crm.url, KEY, timeout_s=3),
                 devices=SiteDevices.load(CONFIG_DIR / "site_devices.example.json"),
                 log=lambda m: None, **kw)


def test_push_sends_everything_in_order_and_marks_it(cfg: AgentConfig, crm: FakeCrm) -> None:
    a = _agent(cfg, crm)
    for i in range(250):
        a.outbox.append("weight.sample", {"grams": i})
    res = a.push()
    assert res["acked_seq"] == 250 and a.outbox.stats()["pending"] == 0
    assert sorted(crm.events) == list(range(1, 251))
    env = crm.events[1]
    assert env["site_id"] == "TN01" and env["hub_id"] == "laptop-bench"
    assert len(crm.requests) == 3  # chunks of 100


def test_offline_keeps_events_then_catches_up(cfg: AgentConfig, crm: FakeCrm) -> None:
    a = _agent(cfg, crm)
    a.client = CrmClient("http://127.0.0.1:9", KEY, timeout_s=1)  # nothing listens there
    a.outbox.append("weight.sample", {"grams": 1})
    res = a.once()
    assert "offline" in res and a.outbox.stats()["pending"] >= 2  # event + hub.status
    a.client = CrmClient(crm.url, KEY, timeout_s=3)
    a.push()
    assert a.outbox.stats()["pending"] == 0


def test_refusal_is_recorded_and_nothing_is_dropped(cfg: AgentConfig, crm: FakeCrm) -> None:
    a = _agent(cfg, crm)
    crm.refuse = 422
    a.outbox.append("weight.sample", {"grams": 1})
    res = a.once()
    assert res["refused"]["status"] == 422
    st = a.outbox.stats()
    assert st["pending"] >= 1 and "MINELOOP_HUB_ID" in st["last_push_error"]["detail"]
    with pytest.raises(Refused):
        a.push()
    crm.refuse = None
    a.push()
    assert a.outbox.stats()["pending"] == 0


def test_crm_that_lost_events_gets_them_again(cfg: AgentConfig, crm: FakeCrm) -> None:
    a = _agent(cfg, crm)
    for i in range(5):
        a.outbox.append("weight.sample", {"grams": i})
    a.push()
    # CRM database restored from an older backup: it only has 1..2 now.
    for s in (3, 4, 5):
        crm.ids.discard(crm.events.pop(s)["event_id"])
    a.outbox.append("weight.sample", {"grams": 99})
    a.push()  # CRM answers acked 2 for seq 6 -> agent rewinds and resends 3..6
    a.push()
    assert sorted(crm.events) == [1, 2, 3, 4, 5, 6]
    assert a.outbox.acked_seq() == 6


def test_sms_dry_run_never_takes_a_job(cfg: AgentConfig, crm: FakeCrm) -> None:
    crm.jobs = [{"id": "6f1c1d7e-2a8b-4c1e-9a55-0d1f0e8b7a11", "to": "+919000000001",
                 "text": "Order dispatched", "state": "pending"}]
    sent: List[str] = []
    a = _agent(cfg, crm, sender=lambda to, text: sent.append(to) or ("sent", "ok"))
    res = a.sms_pass()
    assert res["mode"] == "dry-run" and res["seen"] == 1
    assert sent == [] and crm.claims == 0


def test_sms_live_sends_once_and_reports(cfg: AgentConfig, crm: FakeCrm, tmp_path: Path) -> None:
    job = "6f1c1d7e-2a8b-4c1e-9a55-0d1f0e8b7a11"
    crm.jobs = [{"id": job, "to": "+919000000001", "text": "Order dispatched", "state": "pending"}]
    sent: List[str] = []
    cfg.sms_live = True
    a = _agent(cfg, crm, sender=lambda to, text: sent.append(to) or ("sent", "ok"))
    assert a.sms_pass()["sent"] == 1
    # The CRM offers it again (our report had not arrived): it is not sent twice.
    crm.jobs[0]["state"] = "pending"
    assert a.sms_pass()["repeated"] == 1
    assert sent == ["+919000000001"]
    a.push()
    statuses = [e for e in crm.events.values() if e["type"] == "sms.status"]
    assert len(statuses) == 2 and all(e["data"]["status"] == "sent" for e in statuses)
    a.outbox.close()
    for f in tmp_path.glob("outbox.db*"):
        assert b"9000000001" not in f.read_bytes()


def test_uncertain_send_is_not_retried(cfg: AgentConfig, crm: FakeCrm) -> None:
    job = "6f1c1d7e-2a8b-4c1e-9a55-0d1f0e8b7a12"
    crm.jobs = [{"id": job, "to": "+919000000001", "text": "x", "state": "pending"}]
    calls: List[int] = []
    cfg.sms_live = True
    a = _agent(cfg, crm, sender=lambda to, text: calls.append(1) or ("uncertain", "timed out"))
    a.sms_pass()
    crm.jobs[0]["state"] = "pending"
    a.sms_pass()
    assert len(calls) == 1
    last = a.outbox.unsent()[-1]
    assert last.data["status"] == "failed" and "not resent" in last.data["detail"]


def test_bad_key_is_refused_not_offline(crm: FakeCrm) -> None:
    with pytest.raises(Refused) as exc:
        CrmClient(crm.url, "ml_edge_wrong").push_events([{"x": 1}])
    assert exc.value.status == 401
    with pytest.raises(Offline):
        CrmClient("http://127.0.0.1:9", KEY, timeout_s=1).sms_jobs(claim=False)
