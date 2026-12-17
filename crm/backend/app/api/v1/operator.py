"""Operator actions share the existing site, verifier and release gates."""

import base64
import io
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image
from pydantic import AwareDatetime, BaseModel, Field, condecimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.core.security import public_rate_limiter
from app.models.entities import Block, Buyer, CubeReading, DispatchLoad, HubEvent, QualityTest
from app.schemas.crm import BlockOut, ProductClassType, QualityTestCreate
from app.services.release_gate import record_quality_test_and_gate

router = APIRouter()
Actor = Annotated[ActorContext, Depends(get_current_actor)]
DB = Annotated[AsyncSession, Depends(get_db)]
QA = {"OrgAdmin", "QALabVerifier"}
path = "/sites/{site_id}/blocks/{block_id}"


async def locked(db, site_id, block_id, status):
    block = await db.scalar(
        select(Block).where(Block.id == block_id, Block.site_id == site_id).with_for_update()
    )
    if not block or block.status != status:
        raise HTTPException(409, f"Expected a {status} lot at this site")
    return block


class Reading(BaseModel):
    cube: int = Field(gt=0, le=9999)
    kind: Literal["strength", "weight"]
    value: condecimal(gt=0, max_digits=8, decimal_places=3)
    photo: str | None = Field(default=None, max_length=1500000)


def display_photo(data):
    try:
        with Image.open(
            io.BytesIO(base64.b64decode(data or "", validate=True)), formats=["JPEG"]
        ) as image:
            if max(image.size) > 1920:
                raise ValueError
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=90)
            return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "A clear JPEG display photo is required") from exc


@router.post(path + "/readings")
async def save_reading(site_id: UUID, block_id: UUID, payload: Reading, actor: Actor, db: DB):
    actor.require_site_role(site_id, QA)
    photo = display_photo(payload.photo) if payload.kind == "strength" else None
    await locked(db, site_id, block_id, "PendingTest")
    row = CubeReading(
        block_id=block_id,
        actor_id=actor.user.id,
        photo=photo,
        **payload.model_dump(exclude={"photo"}),
    )
    db.add(row)
    await db.commit()
    return {"saved": True}


@router.get(path + "/readings")
async def readings(site_id: UUID, block_id: UUID, actor: Actor, db: DB):
    actor.require_site_role(site_id, QA)
    rows = await db.execute(
        select(CubeReading.id, CubeReading.cube, CubeReading.kind, CubeReading.value)
        .join(Block)
        .where(Block.site_id == site_id, Block.id == block_id)
        .order_by(CubeReading.recorded.desc())
    )
    return [dict(r) for r in rows.mappings()]


class Decision(BaseModel):
    reading: UUID | None = None
    outcome: Literal["Pass", "Fail"]
    product: ProductClassType | None = None


@router.post(path + "/decision")
async def decide(site_id: UUID, block_id: UUID, payload: Decision, actor: Actor, db: DB):
    actor.require_site_role(site_id, QA)
    await locked(db, site_id, block_id, "PendingTest")
    row = await db.scalar(
        select(CubeReading).where(
            CubeReading.block_id == block_id,
            CubeReading.kind == "strength",
            CubeReading.id == payload.reading,
        )
    )
    if not row and (payload.reading or payload.outcome == "Pass"):
        raise HTTPException(409, "Select a saved strength for this lot")
    test = QualityTestCreate(
        block_id=block_id,
        outcome=payload.outcome,
        assigned_product_class=payload.product,
        compression_mpa=row.value if row else None,
        proof_ref=f"Cube {row.cube} / {row.id}" if row else None,
    )
    await record_quality_test_and_gate(
        db, site_id=site_id, payload=test, verifier_user_id=actor.user.id
    )
    return {"saved": True}


@router.get("/public/passports/{token}/display", dependencies=[Depends(public_rate_limiter)])
async def display(token: str, db: DB):
    result = (
        await db.execute(
            select(QualityTest.proof_ref, Block.id, QualityTest.compression_mpa)
            .join(Block)
            .where(
                Block.qr_token == token,
                Block.status.in_(["Released", "Dispatched"]),
                QualityTest.outcome == "Pass",
            )
        )
    ).first()
    if result and result.proof_ref:
        try:
            key = UUID(result.proof_ref.split(" / ")[-1])
        except ValueError:
            raise HTTPException(404)
        row = await db.get(CubeReading, key)
        if (
            row
            and row.block_id == result.id
            and row.photo
            and row.value == result.compression_mpa
            and result.proof_ref == f"Cube {row.cube} / {row.id}"
        ):
            return Response(row.photo, media_type="image/jpeg")
    raise HTTPException(404)


class Load(BaseModel):
    buyer_id: UUID
    due: AwareDatetime


@router.post(path + "/load")
async def load(site_id: UUID, block_id: UUID, payload: Load, actor: Actor, db: DB):
    actor.require_site_role(site_id, {"OrgAdmin", "DispatchManager"})
    await locked(db, site_id, block_id, "Released")
    if not await db.scalar(
        select(Buyer.id).where(
            Buyer.site_id == site_id, Buyer.id == payload.buyer_id, Buyer.active.is_(True)
        )
    ):
        raise HTTPException(404, "Buyer unavailable")
    if await db.get(DispatchLoad, block_id):
        raise HTTPException(409, "Already loaded")
    db.add(DispatchLoad(block_id=block_id, actor_id=actor.user.id, **payload.model_dump()))
    await db.commit()
    return {"saved": True}


@router.get("/sites/{site_id}/loads")
async def loads(site_id: UUID, actor: Actor, db: DB):
    actor.require_site_role(site_id, ALL_ROLES)
    rows = await db.execute(
        select(
            DispatchLoad.block_id,
            DispatchLoad.buyer_id,
            DispatchLoad.due,
            Block.lot_code,
            Buyer.organization_name,
        )
        .select_from(DispatchLoad)
        .join(Block, Block.id == DispatchLoad.block_id)
        .join(Buyer, Buyer.id == DispatchLoad.buyer_id)
        .where(Block.site_id == site_id, Buyer.site_id == site_id, Block.status == "Released")
        .order_by(DispatchLoad.due)
    )
    return [dict(r) for r in rows.mappings()]


@router.get("/sites/{site_id}/operator-lots", response_model=list[BlockOut])
async def active_lots(site_id: UUID, actor: Actor, db: DB):
    actor.require_site_role(site_id, ALL_ROLES)
    # Resolve short voice identifiers across all open lots, including older batches.
    return (
        await db.scalars(
            select(Block)
            .where(Block.site_id == site_id, Block.status != "Dispatched")
            .order_by(Block.created_at.desc())
        )
    ).all()


@router.get("/sites/{site_id}/bags/{bag}")
async def bag_status(site_id: UUID, bag: int, actor: Actor, db: DB):
    actor.require_site_role(site_id, ALL_ROLES)
    event = await db.scalar(
        select(HubEvent)
        .where(
            HubEvent.site_id == site_id,
            HubEvent.event_type == "bag.status",
            HubEvent.projection == "stored",
            HubEvent.clock_synced.is_(True),
            HubEvent.data["bag"].as_integer() == bag,
        )
        .order_by(HubEvent.event_time.desc())
        .limit(1)
    )
    if not event:
        return None
    return {
        "event_time": event.event_time,
        "weight_kg": event.data["weight_kg"],
        "hours_to_ready": event.data["hours_to_ready"],
    }
