"""Hub event ingest and projection (D-26, D-36, D-37).

Rules (System Design 10.2):
- every event is stored once, keyed by event_id (resends are counted as duplicates);
- within a stream, seq must be unique; the reply says the highest seq with no gap
  below it (acked_seq) and lists the missing ranges, so the hub resends from there;
- the CRM builds its records (batches, water telemetry, SMS jobs, device registry)
  from the events. Nothing here sends anything to site hardware (D-27).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    Batch,
    EdgeDevice,
    EdgeStream,
    HubEvent,
    Order,
    Site,
    SmsOutbox,
    WaterTelemetry,
)
from app.schemas.edge import EVENT_TYPES, EventBatchOut, HubEventIn

MAX_GAPS_REPORTED = 20
SMS_MAX_ATTEMPTS = 3

# Event types that are only kept in the event store (no CRM record to update).
STORE_ONLY = {"bag.status", "weight.sample", "pump.changed", "fault.cleared"}

_STATUS_RANK = {"Intake": 0, "Dewatering": 1, "CakeReady": 2, "Completed": 3}


class IngestRejected(Exception):
    """The whole request is refused (configuration mismatch or seq conflict)."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass
class _Outcome:
    stored: int = 0
    duplicates: int = 0
    quarantined: int = 0
    unknown: set[str] = field(default_factory=set)


def _aware(dt: datetime | None) -> datetime | None:
    # SQLite (tests) gives back naive datetimes; Postgres gives aware ones.
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def ingest_events(
    db: AsyncSession, device: EdgeDevice, events: list[HubEventIn]
) -> EventBatchOut:
    site = await db.get(Site, device.site_id)
    if site is None:  # pragma: no cover - FK guarantees it
        raise IngestRejected(409, "Device site not found.")

    stream_ids = {e.stream_id for e in events}
    if len(stream_ids) != 1:
        raise IngestRejected(422, "All events in one request must share one stream_id.")
    for e in events:
        if e.site_id != site.site_code:
            raise IngestRejected(
                422,
                f"Event seq {e.seq} has site_id {e.site_id!r} but this key belongs to site "
                f"{site.site_code!r}. Fix MINELOOP_SITE_ID in the hub config.",
            )
        if e.hub_id != device.device_name:
            raise IngestRejected(
                422,
                f"Event seq {e.seq} has hub_id {e.hub_id!r} but this key was issued to "
                f"{device.device_name!r}. Fix MINELOOP_HUB_ID in the hub config.",
            )
    seqs = [e.seq for e in events]
    if len(seqs) != len(set(seqs)):
        raise IngestRejected(422, "Duplicate seq inside one request.")

    stream_uuid = next(iter(stream_ids))
    stream = (
        await db.execute(
            select(EdgeStream).where(
                EdgeStream.edge_device_id == device.id, EdgeStream.stream_id == stream_uuid
            )
        )
    ).scalar_one_or_none()
    if stream is None:
        stream = EdgeStream(edge_device_id=device.id, stream_id=stream_uuid, acked_seq=0, max_seq=0)
        db.add(stream)
        await db.flush()

    known_ids = set(
        (
            await db.execute(
                select(HubEvent.event_id).where(HubEvent.event_id.in_([e.event_id for e in events]))
            )
        )
        .scalars()
        .all()
    )
    taken = {
        seq: ev_id
        for seq, ev_id in (
            await db.execute(
                select(HubEvent.seq, HubEvent.event_id).where(
                    HubEvent.stream_pk == stream.id, HubEvent.seq.in_(seqs)
                )
            )
        ).all()
    }
    for e in events:
        if e.event_id not in known_ids and e.seq in taken:
            raise IngestRejected(
                409,
                f"seq {e.seq} in stream {stream_uuid} already holds a different event. "
                "The hub outbox was probably restored from an old copy; start a new stream.",
            )

    out = _Outcome()
    now = datetime.now(UTC)
    for e in sorted(events, key=lambda x: x.seq):
        if e.event_id in known_ids:
            out.duplicates += 1
            continue
        row = HubEvent(
            event_id=e.event_id,
            site_id=device.site_id,
            edge_device_id=device.id,
            stream_pk=stream.id,
            seq=e.seq,
            event_type=e.type,
            event_time=e.time,
            clock_synced=e.clock_synced,
            uptime_s=e.uptime_s,
            batch_code=e.batch_id,
            data=e.data,
            received_at=now,
        )
        await _project(db, device, site, e, row, out)
        db.add(row)
        out.stored += 1
        if row.projection == "quarantined":
            out.quarantined += 1
        known_ids.add(e.event_id)

    await db.flush()
    stream.max_seq = max(stream.max_seq, max(seqs))
    stream.acked_seq, gaps = await _advance(db, stream)
    if out.stored:
        stream.last_event_at = now
    device.last_seen_at = now
    await db.commit()

    return EventBatchOut(
        stream_id=stream_uuid,
        acked_seq=stream.acked_seq,
        max_seq=stream.max_seq,
        stored=out.stored,
        duplicates=out.duplicates,
        quarantined=out.quarantined,
        unknown_types=sorted(out.unknown),
        gaps=gaps,
    )


async def _advance(db: AsyncSession, stream: EdgeStream) -> tuple[int, list[tuple[int, int]]]:
    """Return the new contiguous acked_seq and the missing ranges above it."""
    later = (
        (
            await db.execute(
                select(HubEvent.seq)
                .where(HubEvent.stream_pk == stream.id, HubEvent.seq > stream.acked_seq)
                .order_by(HubEvent.seq)
            )
        )
        .scalars()
        .all()
    )
    acked = stream.acked_seq
    gaps: list[tuple[int, int]] = []
    expect = acked + 1
    contiguous = True
    for s in later:
        if s == expect and contiguous:
            acked = s
        elif s > expect:
            contiguous = False
            if len(gaps) < MAX_GAPS_REPORTED:
                gaps.append((expect, s - 1))
        expect = s + 1
    return acked, gaps


# --------------------------------------------------------------------------- projection


async def _project(
    db: AsyncSession, device: EdgeDevice, site: Site, e: HubEventIn, row: HubEvent, out: _Outcome
) -> None:
    spec = EVENT_TYPES.get(e.type)
    if spec is None:
        row.projection = "stored"
        row.projection_error = "unknown event type for this CRM version"
        out.unknown.add(e.type)
        return
    model, needs_batch = spec
    try:
        data = model.model_validate(e.data)
    except ValidationError as exc:
        row.projection = "quarantined"
        row.projection_error = _short(exc)
        return
    if needs_batch and not e.batch_id:
        row.projection = "quarantined"
        row.projection_error = f"{e.type} needs batch_id"
        return
    if e.type in STORE_ONLY:
        row.projection = "stored"
        return

    batch: Batch | None = None
    if e.batch_id:
        batch = await _get_or_create_batch(db, site, e.batch_id, e.time)
        if batch is None:
            row.projection = "quarantined"
            row.projection_error = "batch_id belongs to another site"
            return

    handler = _HANDLERS[e.type]
    err = await handler(db, device, e, data, batch)
    if err:
        row.projection = "quarantined"
        row.projection_error = err
    else:
        row.projection = "applied"


def _short(exc: ValidationError) -> str:
    first = exc.errors()[0]
    loc = ".".join(str(p) for p in first.get("loc", ()))
    return f"data.{loc}: {first.get('msg', 'invalid')}"[:300]


async def _get_or_create_batch(
    db: AsyncSession, site: Site, code: str, at: datetime
) -> Batch | None:
    batch = (await db.execute(select(Batch).where(Batch.batch_code == code))).scalar_one_or_none()
    if batch is None:
        # Events can arrive out of order after a gap; whichever comes first creates it.
        batch = Batch(
            site_id=site.id,
            batch_code=code,
            intake_at=at,
            flocculation_log={},
            dewatering_status="Intake",
        )
        db.add(batch)
        await db.flush()
        return batch
    if batch.site_id != site.id:
        return None
    return batch


def _advance_status(batch: Batch, status: str) -> None:
    if _STATUS_RANK.get(status, -1) > _STATUS_RANK.get(batch.dewatering_status, -1):
        batch.dewatering_status = status


def _log(batch: Batch, key: str, value: Any, *, append: bool = False) -> None:
    log = dict(batch.flocculation_log or {})
    hub = dict(log.get("hub", {}))
    if append:
        hub[key] = [*hub.get(key, []), value]
    else:
        hub[key] = value
    log["hub"] = hub
    batch.flocculation_log = log  # reassign so the JSON change is saved


def _water_row(
    device: EdgeDevice, e: HubEventIn, batch: Batch | None, **kw: Any
) -> WaterTelemetry:
    return WaterTelemetry(
        site_id=device.site_id,
        batch_id=batch.id if batch else None,
        edge_device_id=device.id,
        idempotency_key=f"evt-{e.event_id}",
        recorded_at=e.time,
        raw_snapshot={"event_type": e.type, "seq": e.seq, "data": e.data},
        **kw,
    )


async def _batch_started(db, device, e, data, batch) -> str | None:
    batch.intake_at = e.time
    _log(batch, "started", {"time": e.time.isoformat(), "operator": data.operator,
                            "start_weight_g": data.start_weight_g})
    return None


async def _batch_dosed(db, device, e, data, batch) -> str | None:
    _log(batch, "doses", {"time": e.time.isoformat(), "product": data.product, "dose": data.dose},
         append=True)
    return None


async def _batch_bag_filled(db, device, e, data, batch) -> str | None:
    _log(batch, "bag_filled", {"time": e.time.isoformat(), "sludge_mass_g": data.sludge_mass_g})
    _advance_status(batch, "Dewatering")
    return None


async def _water_graded(db, device, e, data, batch) -> str | None:
    degraded = data.over_range or not data.outlet_confirmed
    db.add(_water_row(device, e, batch, turbidity_health="Degraded" if degraded else "OK"))
    return None


async def _water_credited(db, device, e, data, batch) -> str | None:
    litres = Decimal(str(round(data.litres, 3)))
    col = {"A": "grade_a_litres", "B": "grade_b_litres", "C": "grade_c_litres"}[data.grade]
    db.add(_water_row(device, e, batch, **{col: litres}))
    return None


async def _fault(db, device, e, data, batch) -> str | None:
    # The hub has already alerted on site by SMS (System Design 10.5); a late CRM
    # SMS about an old fault would mislead, so nothing is queued here.
    db.add(
        _water_row(
            device, e, batch,
            turbidity_health="Fault" if data.node == "station2" else "OK",
            failsafe_triggered=True,
            fault_codes=[data.code],
        )
    )
    return None


async def _batch_ready(db, device, e, data, batch) -> str | None:
    batch.cake_ready_at = e.time
    _advance_status(batch, "CakeReady")
    return None


async def _batch_closed(db, device, e, data, batch) -> str | None:
    totals = data.totals_l.model_dump() if data.totals_l else None
    _log(batch, "closed", {"time": e.time.isoformat(), "end_reason": data.end_reason,
                           "hub_totals_l": totals})
    _advance_status(batch, "Completed")
    return None


async def _sms_status(db, device, e, data, batch) -> str | None:
    job = (
        await db.execute(
            select(SmsOutbox).where(SmsOutbox.id == data.job_id, SmsOutbox.site_id == device.site_id)
        )
    ).scalar_one_or_none()
    if job is None:
        return "SMS job not found for this site"
    if job.status == "Sent":
        return None  # a late 'failed' never undoes a confirmed send
    if data.status == "sent":
        job.status = "Sent"
        job.sent_at = e.time
        job.error_detail = None
    else:
        job.error_detail = (data.detail or "send failed")[:300]
        job.status = "Failed" if (job.attempts or 0) >= SMS_MAX_ATTEMPTS else "Pending"
        job.claimed_at = None
        job.claimed_by_device_id = None
    if job.order_id is not None and job.status in ("Sent", "Failed"):
        order = await db.get(Order, job.order_id)
        if order is not None:
            order.sms_status = job.status
    return None


async def _hub_status(db, device, e, data, batch) -> str | None:
    prev = _aware(device.status_at)
    if prev is None or e.time >= prev:
        device.agent_version = data.agent_version
        snapshot = data.model_dump(mode="json")
        kept = (device.status_snapshot or {}).get("dashboard")
        if kept is not None:  # the laptop dashboard copy arrives separately (D-85)
            snapshot["dashboard"] = kept
        device.status_snapshot = snapshot
        device.status_at = e.time
    return None


_HANDLERS = {
    "batch.started": _batch_started,
    "batch.dosed": _batch_dosed,
    "batch.bag_filled": _batch_bag_filled,
    "water.graded": _water_graded,
    "water.credited": _water_credited,
    "fault": _fault,
    "batch.ready": _batch_ready,
    "batch.closed": _batch_closed,
    "sms.status": _sms_status,
    "hub.status": _hub_status,
}


__all__ = ["IngestRejected", "ingest_events"]
