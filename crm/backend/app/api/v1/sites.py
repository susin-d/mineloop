"""Sites, Product Lines, CO2 Emission Factors, Edge Device Keys & Notification Config."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.core.hashing import hash_device_key
from app.core.storage import EvidenceStorageClient
from app.models.entities import (
    CO2EmissionFactor,
    EdgeDevice,
    ProductLine,
    Site,
    SiteNotificationConfig,
)
from app.schemas.crm import (
    CO2FactorCreate,
    CO2FactorOut,
    EdgeDeviceCreate,
    EdgeDeviceOut,
    EdgeDeviceProvisioned,
    NotificationConfigOut,
    NotificationConfigUpdate,
    PresignUploadRequest,
    PresignUploadResponse,
    ProductLineCreate,
    ProductLineOut,
    SiteCreate,
    SiteOut,
)

router = APIRouter(tags=["sites"])


@router.get("/sites", response_model=list[SiteOut])
async def list_sites(
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[Site]:
    if actor.is_super_admin:
        stmt = select(Site).where(Site.active.is_(True)).order_by(Site.site_code.asc())
    else:
        site_ids = list(actor.memberships.keys())
        if not site_ids:
            return []
        stmt = (
            select(Site)
            .where(Site.id.in_(site_ids), Site.active.is_(True))
            .order_by(Site.site_code.asc())
        )
    return list((await db.execute(stmt)).scalars().all())


@router.post("/sites", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
async def create_site(
    payload: SiteCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Site:
    if not actor.is_super_admin:
        raise HTTPException(status_code=403, detail="Only the platform administrator can create quarry sites.")
    existing = (
        await db.execute(select(Site).where(Site.site_code == payload.site_code))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Site code already exists.")

    site = Site(
        site_code=payload.site_code,
        name=payload.name,
        district=payload.district,
        state=payload.state,
    )
    db.add(site)
    await db.flush()
    db.add(SiteNotificationConfig(site_id=site.id))
    db.add_all([
        ProductLine(site_id=site.id, code="C", binder_type="cement", name="OPC Cement Line"),
        ProductLine(site_id=site.id, code="G", binder_type="geopolymer", name="Geopolymer Line"),
    ])
    await db.commit()
    await db.refresh(site)
    return site


@router.get("/sites/{site_id}/product-lines", response_model=list[ProductLineOut])
async def list_product_lines(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[ProductLine]:
    actor.require_site_role(site_id, ALL_ROLES)
    return list(
        (
            await db.execute(
                select(ProductLine)
                .where(ProductLine.site_id == site_id, ProductLine.active.is_(True))
                .order_by(ProductLine.code.asc())
            )
        )
        .scalars()
        .all()
    )


@router.post(
    "/sites/{site_id}/product-lines",
    response_model=ProductLineOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_product_line(
    site_id: uuid.UUID,
    payload: ProductLineCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> ProductLine:
    actor.require_site_role(site_id, {"OrgAdmin", "QALabVerifier"})
    pline = ProductLine(
        site_id=site_id,
        code=payload.code,
        binder_type=payload.binder_type,
        name=payload.name,
        trial_proof_ref=payload.trial_proof_ref,
    )
    db.add(pline)
    await db.commit()
    await db.refresh(pline)
    return pline


@router.post(
    "/sites/{site_id}/co2-factors",
    response_model=CO2FactorOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_co2_factor(
    site_id: uuid.UUID,
    payload: CO2FactorCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> CO2EmissionFactor:
    actor.require_site_role(site_id, {"OrgAdmin", "QALabVerifier"})
    pline = (
        await db.execute(
            select(ProductLine).where(
                ProductLine.id == payload.product_line_id,
                ProductLine.site_id == site_id,
            )
        )
    ).scalar_one_or_none()
    if pline is None:
        raise HTTPException(status_code=404, detail="Product line not found in this site.")
    factor = CO2EmissionFactor(
        product_line_id=pline.id,
        kg_co2_per_block=payload.kg_co2_per_block,
        verification_status=payload.verification_status,
        proof_ref=payload.proof_ref,
        source_citation=payload.source_citation,
    )
    db.add(factor)
    await db.commit()
    await db.refresh(factor)
    return factor


@router.get("/sites/{site_id}/edge-devices", response_model=list[EdgeDeviceOut])
async def list_edge_devices(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[EdgeDevice]:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    return list(
        (
            await db.execute(
                select(EdgeDevice)
                .where(EdgeDevice.site_id == site_id)
                .order_by(EdgeDevice.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


@router.post(
    "/sites/{site_id}/edge-devices",
    response_model=EdgeDeviceProvisioned,
    status_code=status.HTTP_201_CREATED,
)
async def provision_edge_device(
    site_id: uuid.UUID,
    payload: EdgeDeviceCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> EdgeDeviceProvisioned:
    actor.require_site_role(site_id, {"OrgAdmin"})
    raw_key = f"ml_edge_{secrets.token_urlsafe(24)}"
    device = EdgeDevice(
        site_id=site_id,
        device_name=payload.device_name,
        api_key_hash=hash_device_key(raw_key),
    )
    db.add(device)
    await db.commit()
    await db.refresh(device)
    return EdgeDeviceProvisioned(
        id=device.id,
        site_id=device.site_id,
        device_name=device.device_name,
        raw_api_key=raw_key,
    )


@router.get("/sites/{site_id}/notification-config", response_model=NotificationConfigOut)
async def get_notification_config(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> SiteNotificationConfig:
    actor.require_site_role(site_id, ALL_ROLES)
    cfg = (
        await db.execute(
            select(SiteNotificationConfig).where(SiteNotificationConfig.site_id == site_id)
        )
    ).scalar_one_or_none()
    if cfg is None:
        cfg = SiteNotificationConfig(site_id=site_id)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


@router.put("/sites/{site_id}/notification-config", response_model=NotificationConfigOut)
async def update_notification_config(
    site_id: uuid.UUID,
    payload: NotificationConfigUpdate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> SiteNotificationConfig:
    actor.require_site_role(site_id, {"OrgAdmin", "DispatchManager"})
    cfg = (
        await db.execute(
            select(SiteNotificationConfig).where(SiteNotificationConfig.site_id == site_id)
        )
    ).scalar_one_or_none()
    if cfg is None:
        cfg = SiteNotificationConfig(site_id=site_id)
        db.add(cfg)
    cfg.operator_alert_phones = payload.operator_alert_phones
    cfg.sms_enabled = payload.sms_enabled
    cfg.whatsapp_mode = payload.whatsapp_mode
    cfg.sms_min_interval_s = payload.sms_min_interval_s
    cfg.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(cfg)
    return cfg


@router.post("/sites/{site_id}/uploads/presign", response_model=PresignUploadResponse)
async def presign_evidence_upload(
    site_id: uuid.UUID,
    payload: PresignUploadRequest,
    actor: ActorContext = Depends(get_current_actor),
) -> PresignUploadResponse:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator", "QALabVerifier"})
    client = EvidenceStorageClient()
    try:
        res = client.create_presigned_upload(
            site_id=str(site_id),
            category=payload.category,
            content_type=payload.content_type,
            content_length=payload.content_length,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PresignUploadResponse(
        object_key=res.object_key,
        upload_url=res.upload_url,
        expires_in=res.expires_in,
    )
