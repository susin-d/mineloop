from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.gsm import validate_phone

RoleType = Literal["OrgAdmin", "PlantOperator", "QALabVerifier", "DispatchManager"]
BinderType = Literal["cement", "geopolymer"]
ProductLineCode = Literal["C", "G"]
ProductClassType = Literal["Landscaping", "Masonry_IS2185", "Paver_IS15658"]
BlockStatusType = Literal["Pressed", "Curing", "PendingTest", "Released", "Held", "Dispatched"]
DewateringStatusType = Literal["Intake", "Dewatering", "CakeReady", "Completed", "Faulted"]
TurbidityHealthType = Literal["OK", "Degraded", "Fault"]
TestOutcomeType = Literal["Pass", "Fail"]
VerificationStatusType = Literal["Provisional", "Verified"]
WhatsappModeType = Literal["wa_me", "cloud_api", "disabled"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Sites, Memberships, Edge Devices & Notification Config ---


class SiteCreate(BaseModel):
    site_code: str = Field(..., pattern=r"^[A-Z0-9]{2,12}$")
    name: str = Field(..., min_length=2, max_length=120)
    district: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)


class SiteOut(ORMModel):
    id: uuid.UUID
    site_code: str
    name: str
    district: str
    state: str
    active: bool
    created_at: datetime


class EdgeDeviceCreate(BaseModel):
    device_name: str = Field(..., min_length=2, max_length=80)


class EdgeDeviceProvisioned(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    device_name: str
    raw_api_key: str  # Returned ONCE at creation time


class EdgeDeviceOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    device_name: str
    agent_version: str | None = None
    status_at: datetime | None = None
    last_seen_at: datetime | None
    active: bool
    created_at: datetime


class NotificationConfigUpdate(BaseModel):
    operator_alert_phones: list[str] = Field(default_factory=list)
    sms_enabled: bool = False
    whatsapp_mode: WhatsappModeType = "wa_me"
    sms_min_interval_s: int = Field(default=120, ge=10, le=3600)

    @field_validator("operator_alert_phones")
    @classmethod
    def _validate_phones(cls, values: list[str]) -> list[str]:
        return [validate_phone(v) for v in values]


class NotificationConfigOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    operator_alert_phones: list[str]
    sms_enabled: bool
    whatsapp_mode: str
    sms_min_interval_s: int
    updated_at: datetime


# --- Product Lines & CO2 Factors ---


class ProductLineCreate(BaseModel):
    code: ProductLineCode
    binder_type: BinderType
    name: str = Field(..., min_length=2, max_length=100)
    trial_proof_ref: str | None = None


class ProductLineOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    code: str
    binder_type: str
    name: str
    trial_proof_ref: str | None
    active: bool


class CO2FactorCreate(BaseModel):
    product_line_id: uuid.UUID
    kg_co2_per_block: Decimal = Field(..., ge=Decimal(0))
    verification_status: VerificationStatusType = "Provisional"
    proof_ref: str | None = None
    source_citation: str = Field(..., min_length=3, max_length=300)


class CO2FactorOut(ORMModel):
    id: uuid.UUID
    product_line_id: uuid.UUID
    kg_co2_per_block: Decimal
    verification_status: str
    proof_ref: str | None
    source_citation: str
    effective_from: datetime
    active: bool


# --- Batches & Water Telemetry ---


class BatchCreate(BaseModel):
    batch_code: str | None = None
    flocculation_log: dict[str, Any] = Field(default_factory=dict)
    dewatering_status: DewateringStatusType = "Intake"
    evidence_photo_key: str | None = None
    notes: str | None = None


class BatchUpdate(BaseModel):
    dewatering_status: DewateringStatusType | None = None
    flocculation_log: dict[str, Any] | None = None
    cake_ready: bool | None = None
    evidence_photo_key: str | None = None
    notes: str | None = None


class BatchOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    batch_code: str
    intake_at: datetime
    flocculation_log: dict[str, Any]
    dewatering_status: str
    cake_ready_at: datetime | None
    evidence_photo_key: str | None
    notes: str | None
    created_at: datetime


class TelemetryPointIn(BaseModel):
    idempotency_key: str = Field(..., min_length=6, max_length=128)
    batch_code: str | None = None
    recorded_at: datetime
    grade_a_litres: Decimal = Field(default=Decimal(0), ge=Decimal(0))
    grade_b_litres: Decimal = Field(default=Decimal(0), ge=Decimal(0))
    grade_c_litres: Decimal = Field(default=Decimal(0), ge=Decimal(0))
    turbidity_health: TurbidityHealthType = "OK"
    failsafe_triggered: bool = False
    fault_codes: list[str] = Field(default_factory=list)
    raw_snapshot: dict[str, Any] = Field(default_factory=dict)


class TelemetrySyncRequest(BaseModel):
    records: list[TelemetryPointIn] = Field(..., min_length=1, max_length=500)


class TelemetrySyncResponse(BaseModel):
    inserted: int
    duplicates_skipped: int
    failsafe_alerts_queued: int


class WaterSummaryOut(BaseModel):
    grade_a_litres: Decimal
    grade_b_litres: Decimal
    grade_c_litres: Decimal
    failsafe_events: int
    sample_count: int


# --- Blocks, Stage Transitions & Quality Tests ---


class BlockCreate(BaseModel):
    batch_id: uuid.UUID
    product_line_id: uuid.UUID
    quantity: int = Field(..., gt=0)
    press_force_kn: Decimal | None = Field(default=None, ge=Decimal(0))
    avg_mass_kg: Decimal | None = Field(default=None, gt=Decimal(0))
    avg_density_kg_m3: Decimal | None = Field(default=None, gt=Decimal(0))
    evidence_photo_key: str | None = None
    notes: str | None = None


class BlockStageAdvance(BaseModel):
    target_stage: Literal["Curing", "PendingTest"]
    curing_log: dict[str, Any] | None = None
    evidence_photo_key: str | None = None
    notes: str | None = None


class BlockOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    lot_code: str
    batch_id: uuid.UUID
    product_line_id: uuid.UUID
    product_class: str | None
    quantity: int
    press_force_kn: Decimal | None
    avg_mass_kg: Decimal | None
    avg_density_kg_m3: Decimal | None
    curing_log: dict[str, Any]
    qr_token: str
    status: str
    created_at: datetime
    updated_at: datetime


class QualityTestCreate(BaseModel):
    block_id: uuid.UUID
    outcome: TestOutcomeType
    assigned_product_class: ProductClassType | None = None
    compression_mpa: Decimal | None = Field(default=None, ge=Decimal(0))
    moisture_pct: Decimal | None = Field(default=None, ge=Decimal(0), le=Decimal(100))
    lab_certificate_key: str | None = None
    proof_ref: str | None = None
    notes: str | None = None


class QualityTestOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    block_id: uuid.UUID
    tested_at: datetime
    outcome: str
    assigned_product_class: str | None
    compression_mpa: Decimal | None
    moisture_pct: Decimal | None
    lab_certificate_key: str | None
    proof_ref: str | None
    notes: str | None


class StageRecordOut(ORMModel):
    seq_no: int
    stage: str
    recorded_at: datetime
    evidence_photo_key: str | None
    payload_json: dict[str, Any]
    prev_hash: str
    record_hash: str


# --- Buyers, Buyer Matching & Orders ---


class BuyerCreate(BaseModel):
    organization_name: str = Field(..., min_length=2, max_length=120)
    contact_name: str = Field(..., min_length=2, max_length=120)
    delivery_district: str = Field(..., min_length=2, max_length=80)
    sms_phone: str
    whatsapp_phone: str | None = None
    whatsapp_opt_in: bool = True
    preferred_product_classes: list[ProductClassType] = Field(default_factory=list)

    @field_validator("sms_phone")
    @classmethod
    def _val_sms(cls, v: str) -> str:
        return validate_phone(v)

    @field_validator("whatsapp_phone")
    @classmethod
    def _val_wa(cls, v: str | None) -> str | None:
        return validate_phone(v) if v else None


class BuyerOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    organization_name: str
    contact_name: str
    delivery_district: str
    sms_phone: str
    whatsapp_phone: str | None
    whatsapp_opt_in: bool
    preferred_product_classes: list[str]
    active: bool


class BuyerMatchOut(BaseModel):
    buyer: BuyerOut
    match_score: int
    reasons: list[str]


class OrderCreate(BaseModel):
    buyer_id: uuid.UUID
    block_ids: list[uuid.UUID] = Field(..., min_length=1)
    notes: str | None = None


class OrderOut(ORMModel):
    id: uuid.UUID
    site_id: uuid.UUID
    order_code: str
    buyer_id: uuid.UUID
    dispatch_slip_code: str
    delivery_code: str
    dispatched_at: datetime
    whatsapp_status: str
    whatsapp_link: str | None
    sms_status: str
    block_ids: list[uuid.UUID] = Field(default_factory=list)
    notes: str | None


# --- Presigned Uploads ---


class PresignUploadRequest(BaseModel):
    category: Literal["batch_photo", "curing_photo", "lab_certificate", "stage_photo"]
    content_type: str
    content_length: int = Field(..., gt=0)


class PresignUploadResponse(BaseModel):
    object_key: str
    upload_url: str
    expires_in: int


# --- Edge SMS Outbox ---


class SmsOutboxItemOut(ORMModel):
    id: uuid.UUID
    recipient_phone: str
    message_text: str
    category: str
    status: str
    created_at: datetime


class SmsOutboxAckIn(BaseModel):
    status: Literal["Sent", "Failed"]
    error_detail: str | None = None


# --- Public QR Block Passport ---


class PassportCO2Out(BaseModel):
    kg_co2_per_block: Decimal
    verification_status: str
    proof_ref: str | None
    source_citation: str


class PublicPassportOut(BaseModel):
    lot_code: str
    status: str
    site_code: str
    site_name: str
    site_district: str
    batch_code: str
    production_date: datetime
    product_line_code: str
    binder_type: str
    product_line_name: str
    product_class: str | None
    quantity: int
    press_force_kn: Decimal | None
    avg_mass_kg: Decimal | None
    avg_density_kg_m3: Decimal | None
    grade_b_curing_confirmed: bool
    water_recovery: WaterSummaryOut
    quality_verification: QualityTestOut | None
    co2_estimate: PassportCO2Out | None
    chain_verified: bool
    chain_errors: list[str]
    stage_records: list[StageRecordOut]
    delivery_code: str | None = None
