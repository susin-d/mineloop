"""Hub -> CRM event contract on the backend side (D-26, D-36).

The single source of the contract is crm/iot/contract/hub_events.schema.json.
tests/test_edge_contract.py fails if these models drift from it.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Grade = Literal["A", "B", "C"]
FaultCode = Field(..., pattern=r"^[A-Z0-9_]{2,40}$")


class _Data(BaseModel):
    # Unknown extra keys are kept in the stored event but ignored here, so a newer
    # hub can add fields without being quarantined by an older CRM.
    model_config = ConfigDict(extra="ignore")


class BatchStarted(_Data):
    operator: str = Field(..., max_length=80)
    start_weight_g: float | None = None


class BatchDosed(_Data):
    product: str = Field(..., max_length=80)
    dose: str = Field(..., max_length=80)


class BagStatus(_Data):
    bag: int = Field(gt=0)
    weight_kg: float = Field(ge=0)
    hours_to_ready: float | None = Field(ge=0)


class BatchBagFilled(_Data):
    sludge_mass_g: float | None = None


class WaterGraded(_Data):
    grade: Grade
    source: Literal["manual", "sensor"]
    ntu: float | None = Field(default=None, ge=0)
    over_range: bool = False
    outlet_confirmed: bool


class WaterCredited(_Data):
    grade: Grade
    litres: float = Field(..., ge=0)


class WeightSample(_Data):
    grams: float


class PumpChanged(_Data):
    state: Literal["run", "stop"]
    reason: str = Field(..., max_length=80)


class Fault(_Data):
    code: str = FaultCode
    node: str = Field(..., max_length=40)
    response: str = Field(..., max_length=120)


class FaultCleared(_Data):
    code: str = FaultCode
    operator: str = Field(..., max_length=80)


class BatchReady(_Data):
    cake_solids_est: float | None = None
    drain_s: int | None = Field(default=None, ge=0)


class GradeTotals(_Data):
    A: float = 0
    B: float = 0
    C: float = 0


class BatchClosed(_Data):
    end_reason: Literal["ready", "operator_ended", "fault"]
    totals_l: GradeTotals | None = None


class SmsStatus(_Data):
    job_id: uuid.UUID
    status: Literal["sent", "failed"]
    detail: str | None = Field(default=None, max_length=300)


class NodeStatus(_Data):
    node_id: str = Field(..., max_length=40)
    kind: Literal["pit", "station1", "station2", "modem", "backup"]
    board: str | None = Field(default=None, max_length=40)
    link: Literal["ok", "lost", "unknown", "disabled"]
    firmware: str | None = None


class ComponentHealth(_Data):
    name: str = Field(max_length=48)
    status: Literal["Healthy", "Warning", "Offline", "Fault", "Unknown"]
    detail: str = Field(max_length=160)
    at: float | None = Field(allow_inf_nan=False)


class HubStatus(_Data):
    practice: bool = False
    components: list[ComponentHealth] = Field(default_factory=list, max_length=64)
    agent_version: str
    hub_version: str | None = None
    mode: Literal["bench", "field"] | None = None
    outbox_pending: int | None = Field(default=None, ge=0)
    sms_live: bool | None = None
    nodes: list[NodeStatus]


class DashboardComponent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    station: str | None = Field(default=None, max_length=16)
    name: str = Field(max_length=48)
    status: Literal["Healthy", "Warning", "Offline", "Fault", "Unknown"]
    detail: str = Field(default="", max_length=160)
    at: float | None = Field(default=None, allow_inf_nan=False)


class DashboardPort(BaseModel):
    model_config = ConfigDict(extra="ignore")
    port: str = Field(default="", max_length=40)
    description: str = Field(default="", max_length=80)
    station: str | None = Field(default=None, max_length=16)
    status: str = Field(default="", max_length=40)


class DashboardSnapshotIn(BaseModel):
    """Latest laptop dashboard copy (D-85). Contract: crm/iot/contract/hub_dashboard.schema.json."""

    model_config = ConfigDict(extra="forbid")
    at: float = Field(allow_inf_nan=False)
    disconnected: bool
    fault: str = Field(default="", max_length=160)
    ack: bool = False
    resetPending: bool = False
    commissioned: bool = False
    scanError: str = Field(default="", max_length=200)
    target: str | None = Field(default=None, max_length=4)
    outlet: str | None = Field(default=None, max_length=4)
    link: bool = False
    components: list[DashboardComponent] = Field(max_length=64)
    ports: list[DashboardPort] = Field(default_factory=list, max_length=16)
    mega: dict[str, Any] = Field(default_factory=dict)
    pit: dict[str, Any] = Field(default_factory=dict)
    optical: dict[str, Any] | None = None
    reported: dict[str, Any] = Field(default_factory=dict)
    frames: dict[str, Any] = Field(default_factory=dict)
    samples: list[dict[str, Any]] = Field(default_factory=list, max_length=60)
    rows: list[dict[str, Any]] = Field(default_factory=list, max_length=30)
    manualNtu: list[dict[str, Any]] = Field(default_factory=list, max_length=30)
    events: list[list[Any]] = Field(default_factory=list, max_length=40)
    signals: list[list[Any]] = Field(default_factory=list, max_length=60)
    builds: dict[str, Any] = Field(default_factory=dict)


# type -> (data model, needs a batch_id)
EVENT_TYPES: dict[str, tuple[type[_Data], bool]] = {
    "batch.started": (BatchStarted, True),
    "batch.dosed": (BatchDosed, True),
    "bag.status": (BagStatus, False),
    "batch.bag_filled": (BatchBagFilled, True),
    "water.graded": (WaterGraded, False),
    "water.credited": (WaterCredited, True),
    "weight.sample": (WeightSample, False),
    "pump.changed": (PumpChanged, False),
    "fault": (Fault, False),
    "fault.cleared": (FaultCleared, False),
    "batch.ready": (BatchReady, True),
    "batch.closed": (BatchClosed, True),
    "sms.status": (SmsStatus, False),
    "hub.status": (HubStatus, False),
}


class HubEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    stream_id: uuid.UUID
    seq: int = Field(..., ge=1)
    site_id: str = Field(..., pattern=r"^[A-Z0-9]{2,12}$")
    hub_id: str = Field(..., min_length=2, max_length=80)
    type: str = Field(..., pattern=r"^[a-z][a-z0-9]*(\.[a-z0-9_]+)?$")
    time: AwareDatetime
    clock_synced: bool
    uptime_s: int = Field(..., ge=0)
    batch_id: str | None = Field(default=None, pattern=r"^BT-[A-Z0-9]{2,12}-[0-9]{6}-[0-9]{2,3}$")
    data: dict[str, Any] = Field(default_factory=dict)


class EventBatchIn(BaseModel):
    events: list[HubEventIn] = Field(..., min_length=1, max_length=200)


class EventBatchOut(BaseModel):
    stream_id: uuid.UUID
    acked_seq: int  # highest seq with no gap below it; the hub may mark 1..acked_seq as sent
    max_seq: int
    stored: int
    duplicates: int
    quarantined: int
    unknown_types: list[str]
    gaps: list[tuple[int, int]]  # missing [from, to] ranges; the hub resends from acked_seq + 1


class SmsJobOut(BaseModel):
    id: uuid.UUID
    to: str
    text: str
    category: str
    attempt: int
    lease_expires_at: datetime | None


class StreamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stream_id: uuid.UUID
    acked_seq: int
    max_seq: int
    first_seen_at: datetime
    last_event_at: datetime | None


class HubEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: uuid.UUID
    seq: int
    event_type: str
    event_time: datetime
    clock_synced: bool
    batch_code: str | None
    data: dict[str, Any]
    projection: str
    projection_error: str | None
    received_at: datetime


class WeightPointOut(BaseModel):
    time: datetime
    grams: float
