"""Hub event outbox ingest, projection, SMS jobs and hub health (D-26, D-27, D-36, D-37)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import SmsOutbox
from tests.conftest import SeedData, as_user

T0 = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
BATCH = "BT-TN01-261211-01"


class Hub:
    """Builds envelopes the way crm/iot/hub_agent does."""

    def __init__(self, key: str, hub_id: str = "laptop-bench", site: str = "TN01") -> None:
        self.key = key
        self.hub_id = hub_id
        self.site = site
        self.stream = str(uuid.uuid4())
        self.seq = 0

    def ev(self, etype: str, data: dict[str, Any], *, batch: str | None = BATCH,
           minutes: float = 0, seq: int | None = None) -> dict[str, Any]:
        if seq is None:
            self.seq += 1
            seq = self.seq
        return {
            "event_id": str(uuid.uuid4()),
            "stream_id": self.stream,
            "seq": seq,
            "site_id": self.site,
            "hub_id": self.hub_id,
            "type": etype,
            "time": (T0 + timedelta(minutes=minutes)).isoformat(),
            "clock_synced": True,
            "uptime_s": int(minutes * 60),
            "batch_id": batch,
            "data": data,
        }

    @property
    def headers(self) -> dict[str, str]:
        return {"X-Device-Key": self.key}


async def _provision(client: AsyncClient, seeded: SeedData, name: str = "laptop-bench") -> str:
    r = await client.post(
        f"/api/v1/sites/{seeded.site_a.id}/edge-devices",
        headers=as_user(seeded.admin.email),
        json={"device_name": name},
    )
    assert r.status_code == 201, r.text
    return r.json()["raw_api_key"]


async def _push(client: AsyncClient, hub: Hub, events: list[dict[str, Any]]):
    return await client.post("/api/v1/edge/events", headers=hub.headers, json={"events": events})


def _lifecycle(hub: Hub) -> list[dict[str, Any]]:
    return [
        hub.ev("hub.status", {"agent_version": "1.0.0", "mode": "bench", "nodes": [
            {"node_id": "pit", "kind": "pit", "board": "NodeMCU", "link": "ok"},
            {"node_id": "st2", "kind": "station2", "board": "Uno", "link": "ok"},
        ]}, batch=None),
        hub.ev("batch.started", {"operator": "op1", "start_weight_g": 0}, minutes=1),
        hub.ev("pump.changed", {"state": "run", "reason": "operator"}, minutes=1.5),
        hub.ev("pump.changed", {"state": "stop", "reason": "level_full"}, minutes=4),
        hub.ev("batch.dosed", {"product": "potash alum", "dose": "see test record"}, minutes=5),
        hub.ev("batch.bag_filled", {"sludge_mass_g": None}, minutes=8),
        hub.ev("weight.sample", {"grams": 4000}, minutes=9),
        hub.ev("water.graded", {"grade": "A", "source": "manual", "ntu": 0.5,
                                "outlet_confirmed": True}, minutes=10),
        hub.ev("water.credited", {"grade": "A", "litres": 1.25}, minutes=11),
        hub.ev("weight.sample", {"grams": 2750}, minutes=11),
        hub.ev("fault", {"code": "LINK_LOST", "node": "station2", "response": "outlet C"},
               minutes=12),
        hub.ev("fault.cleared", {"code": "LINK_LOST", "operator": "op1"}, minutes=13),
        hub.ev("water.graded", {"grade": "C", "source": "manual", "ntu": None,
                                "over_range": True, "outlet_confirmed": True}, minutes=14),
        hub.ev("water.credited", {"grade": "C", "litres": 0.5}, minutes=15),
        hub.ev("batch.ready", {"cake_solids_est": None, "drain_s": 600}, minutes=20),
        hub.ev("batch.closed", {"end_reason": "ready", "totals_l": {"A": 1.25, "B": 0, "C": 0.5}},
               minutes=21),
    ]


@pytest.mark.asyncio
async def test_lifecycle_projects_into_crm_records(client: AsyncClient, seeded: SeedData) -> None:
    hub = Hub(await _provision(client, seeded))
    events = _lifecycle(hub)

    r = await _push(client, hub, events)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["stored"] == len(events)
    assert body["acked_seq"] == len(events)
    assert body["gaps"] == [] and body["quarantined"] == 0 and body["duplicates"] == 0

    # Resending the same events (lost reply) changes nothing.
    r2 = await _push(client, hub, events)
    assert r2.json()["duplicates"] == len(events) and r2.json()["stored"] == 0

    site = seeded.site_a.id
    op = as_user(seeded.operator.email)
    batches = (await client.get(f"/api/v1/sites/{site}/batches", headers=op)).json()
    batch = next(b for b in batches if b["batch_code"] == BATCH)
    assert batch["dewatering_status"] == "Completed"
    assert batch["cake_ready_at"] is not None

    s = (await client.get(f"/api/v1/sites/{site}/batches/{batch['id']}/water-summary",
                          headers=op)).json()
    assert float(s["grade_a_litres"]) == pytest.approx(1.25)
    assert float(s["grade_c_litres"]) == pytest.approx(0.5)
    assert s["failsafe_events"] == 1

    curve = (await client.get(f"/api/v1/sites/{site}/batches/{batch['id']}/weight-curve",
                              headers=op)).json()
    assert [p["grams"] for p in curve] == [4000, 2750]

    hubs = (await client.get(f"/api/v1/sites/{site}/iot/hubs", headers=op)).json()
    assert len(hubs) == 1
    h = hubs[0]
    assert h["online"] is True and h["agent_version"] == "1.0.0"
    assert {n["node_id"] for n in h["status"]["nodes"]} == {"pit", "st2"}
    assert h["streams"][0]["acked_seq"] == len(events)
    assert h["open_faults"] == [] and h["quarantined_events"] == 0


@pytest.mark.asyncio
async def test_gap_is_reported_and_closed_by_resend(client: AsyncClient, seeded: SeedData) -> None:
    hub = Hub(await _provision(client, seeded))
    e = [hub.ev("weight.sample", {"grams": g}, batch=None, minutes=i) for i, g in enumerate(range(5))]

    r = await _push(client, hub, [e[0], e[1], e[3], e[4]])
    assert r.json()["acked_seq"] == 2
    assert r.json()["gaps"] == [[3, 3]]
    assert r.json()["max_seq"] == 5

    r = await _push(client, hub, [e[2]])
    assert r.json()["acked_seq"] == 5 and r.json()["gaps"] == []


@pytest.mark.asyncio
async def test_out_of_order_batch_events_still_build_the_batch(
    client: AsyncClient, seeded: SeedData
) -> None:
    hub = Hub(await _provision(client, seeded))
    started = hub.ev("batch.started", {"operator": "op1"}, minutes=1)
    credited = hub.ev("water.credited", {"grade": "B", "litres": 2.0}, minutes=5)
    r = await _push(client, hub, [credited])  # seq 2 arrives first
    assert r.json()["acked_seq"] == 0 and r.json()["gaps"] == [[1, 1]]
    r = await _push(client, hub, [started])
    assert r.json()["acked_seq"] == 2

    op = as_user(seeded.operator.email)
    batches = (await client.get(f"/api/v1/sites/{seeded.site_a.id}/batches", headers=op)).json()
    assert [b["batch_code"] for b in batches].count(BATCH) == 1


@pytest.mark.asyncio
async def test_bad_data_is_quarantined_not_blocking(client: AsyncClient, seeded: SeedData) -> None:
    hub = Hub(await _provision(client, seeded))
    r = await _push(client, hub, [
        hub.ev("water.credited", {"grade": "A", "litres": -1}),
        hub.ev("water.credited", {"grade": "A"}),
        hub.ev("batch.dosed", {"product": "x", "dose": "y"}, batch=None),
        hub.ev("station3.pressed", {"anything": 1}, batch=None),
        hub.ev("weight.sample", {"grams": 10}, batch=None),
    ])
    body = r.json()
    assert r.status_code == 200
    assert body["acked_seq"] == 5  # the hub is never stuck behind a bad event
    assert body["quarantined"] == 3
    assert body["unknown_types"] == ["station3.pressed"]

    q = (await client.get(
        f"/api/v1/sites/{seeded.site_a.id}/iot/events?projection=quarantined",
        headers=as_user(seeded.operator.email),
    )).json()
    assert len(q) == 3 and all(e["projection_error"] for e in q)


@pytest.mark.asyncio
async def test_wrong_site_or_hub_id_is_refused(client: AsyncClient, seeded: SeedData) -> None:
    key = await _provision(client, seeded)
    wrong_site = Hub(key, site="KA02")
    r = await _push(client, wrong_site, [wrong_site.ev("weight.sample", {"grams": 1}, batch=None)])
    assert r.status_code == 422 and "MINELOOP_SITE_ID" in r.json()["detail"]

    wrong_hub = Hub(key, hub_id="someone-else")
    r = await _push(client, wrong_hub, [wrong_hub.ev("weight.sample", {"grams": 1}, batch=None)])
    assert r.status_code == 422 and "MINELOOP_HUB_ID" in r.json()["detail"]

    r = await client.post("/api/v1/edge/events", headers={"X-Device-Key": "ml_edge_nope"},
                          json={"events": [wrong_hub.ev("weight.sample", {"grams": 1})]})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_seq_conflict_and_new_stream(client: AsyncClient, seeded: SeedData) -> None:
    hub = Hub(await _provision(client, seeded))
    assert (await _push(client, hub, [hub.ev("weight.sample", {"grams": 1}, batch=None)])
            ).status_code == 200

    # Same stream, same seq, different event: an outbox restored from an old copy.
    clash = hub.ev("weight.sample", {"grams": 2}, batch=None, seq=1)
    r = await _push(client, hub, [clash])
    assert r.status_code == 409

    # A fresh outbox (new SD card) starts a new stream at seq 1.
    hub.stream, hub.seq = str(uuid.uuid4()), 0
    r = await _push(client, hub, [hub.ev("weight.sample", {"grams": 3}, batch=None)])
    assert r.status_code == 200 and r.json()["acked_seq"] == 1


@pytest.mark.asyncio
async def test_open_fault_shows_until_cleared(client: AsyncClient, seeded: SeedData) -> None:
    hub = Hub(await _provision(client, seeded))
    await _push(client, hub, [
        hub.ev("fault", {"code": "FILL_TIMEOUT", "node": "pit", "response": "pump stop"},
               batch=None),
    ])
    url = f"/api/v1/sites/{seeded.site_a.id}/iot/hubs"
    op = as_user(seeded.operator.email)
    assert (await client.get(url, headers=op)).json()[0]["open_faults"] == ["FILL_TIMEOUT"]
    await _push(client, hub, [
        hub.ev("fault.cleared", {"code": "FILL_TIMEOUT", "operator": "op1"}, batch=None,
               minutes=1),
    ])
    assert (await client.get(url, headers=op)).json()[0]["open_faults"] == []


@pytest.mark.asyncio
async def test_sms_jobs_claim_lease_and_status(
    client: AsyncClient, seeded: SeedData, db_session: AsyncSession
) -> None:
    hub = Hub(await _provision(client, seeded))
    job = SmsOutbox(site_id=seeded.site_a.id, recipient_phone="+919000000001",
                    message_text="MineLoop order dispatched", category="dispatch", status="Pending")
    other_site = SmsOutbox(site_id=seeded.site_b.id, recipient_phone="+919000000002",
                           message_text="not for this hub", category="dispatch", status="Pending")
    db_session.add_all([job, other_site])
    await db_session.commit()

    # Dry-run look: nothing is taken.
    r = await client.get("/api/v1/edge/sms-jobs?claim=false", headers=hub.headers)
    assert [j["id"] for j in r.json()] == [str(job.id)]
    assert r.json()[0]["lease_expires_at"] is None

    # Claim: the job is leased to this hub and not offered again.
    r = await client.get("/api/v1/edge/sms-jobs", headers=hub.headers)
    assert r.json()[0]["attempt"] == 1 and r.json()[0]["to"] == "+919000000001"
    assert (await client.get("/api/v1/edge/sms-jobs", headers=hub.headers)).json() == []

    # The modem failed: reported as an event, the job goes back for another try.
    await _push(client, hub, [hub.ev("sms.status", {"job_id": str(job.id), "status": "failed",
                                                    "detail": "CMS ERROR"}, batch=None)])
    r = await client.get("/api/v1/edge/sms-jobs", headers=hub.headers)
    assert r.json()[0]["attempt"] == 2

    # Hub lost power before reporting: after the lease the job is offered again.
    await db_session.refresh(job)
    job.claimed_at = datetime.now(UTC) - timedelta(hours=1)
    await db_session.commit()
    r = await client.get("/api/v1/edge/sms-jobs", headers=hub.headers)
    assert r.json()[0]["attempt"] == 3

    await _push(client, hub, [hub.ev("sms.status", {"job_id": str(job.id), "status": "sent"},
                                     batch=None, minutes=1)])
    await db_session.refresh(job)
    assert job.status == "Sent" and job.sent_at is not None

    # A late "failed" never undoes a confirmed send.
    await _push(client, hub, [hub.ev("sms.status", {"job_id": str(job.id), "status": "failed"},
                                     batch=None, minutes=2)])
    await db_session.refresh(job)
    assert job.status == "Sent"
    still = (await db_session.execute(select(SmsOutbox).where(SmsOutbox.id == other_site.id))
             ).scalar_one()
    assert still.status == "Pending"


def _dashboard(at: float = 1797489240.0) -> dict[str, Any]:
    return {
        "at": at,
        "disconnected": True,
        "components": [{"station": "Uno", "name": "Arduino Uno", "status": "Offline",
                        "detail": "No current frames", "at": None}],
        "ports": [{"port": "COM17", "description": "USB serial", "station": "Uno",
                   "status": "Receiving"}],
        "mega": {"link": False, "raw": None},
        "pit": {"board": "Pit node", "link": False},
        "manualNtu": [{"at": at, "ntu": 12.5, "batch": ""}],
        "signals": [[at, "Uno", "IN", "OUTLET A"]],
        "builds": {"uno": {"status": "Passed", "at": at}},
    }


@pytest.mark.asyncio
async def test_dashboard_copy_is_kept_latest_only(client: AsyncClient, seeded: SeedData) -> None:
    """D-85: the laptop dashboard copy is shown read-only and survives hub.status."""
    hub = Hub(await _provision(client, seeded))
    url = "/api/v1/edge/dashboard"
    assert (await client.put(url, json=_dashboard())).status_code in (401, 403)
    assert (await client.put(url, headers=hub.headers,
                             json={**_dashboard(), "limit_a": 5})).status_code == 422
    r = await client.put(url, headers=hub.headers, json=_dashboard())
    assert r.status_code == 200, r.text
    await _push(client, hub, [hub.ev("hub.status", {"agent_version": "1.0.0", "nodes": []},
                                     batch=None)])
    hubs_url = f"/api/v1/sites/{seeded.site_a.id}/iot/hubs"
    h = (await client.get(hubs_url, headers=as_user(seeded.operator.email))).json()[0]
    assert h["agent_version"] == "1.0.0"
    d = h["status"]["dashboard"]
    assert d["manualNtu"][0]["ntu"] == 12.5 and d["ports"][0]["port"] == "COM17"
    assert "limit_a" not in d
    events = (await client.get(f"/api/v1/sites/{seeded.site_a.id}/iot/events",
                               headers=as_user(seeded.operator.email))).json()
    assert all("dashboard" not in (e.get("data") or {}) for e in events)
    big = {**_dashboard(), "scanError": "x" * 200,
           "signals": [[0, "Uno", "IN", "y" * 1200]] * 60}
    assert (await client.put(url, headers=hub.headers, json=big)).status_code == 413
