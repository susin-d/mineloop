"""Platform administration. Site membership cannot confer platform privileges."""

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ActorContext, get_current_actor
from app.core.database import get_db
from app.models.entities import Site, SiteMembership, User
from app.schemas.crm import RoleType

router = APIRouter(prefix="/admin", tags=["admin"])
log = structlog.get_logger("mineloop.admin")


async def require_admin(actor: ActorContext = Depends(get_current_actor)) -> ActorContext:
    if not actor.is_super_admin:
        raise HTTPException(403, "Super administrator access required.")
    return actor


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    active: bool | None = None
    role: RoleType | None = None


@router.get("/users")
async def directory(
    response: Response,
    actor: ActorContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    response.headers["Cache-Control"] = "private, no-store"
    roles: dict[UUID, dict[str, str]] = {}
    for row in await db.scalars(select(SiteMembership)):
        roles.setdefault(row.user_id, {})[str(row.site_id)] = row.role
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "active": u.active,
            "is_super_admin": u.id == actor.user.id,
            "memberships": roles.get(u.id, {}),
        }
        for u in await db.scalars(select(User).order_by(User.full_name, User.id))
    ]


@router.patch("/users/{user_id}", status_code=204)
async def update_access(
    user_id: UUID,
    change: Change,
    site_id: UUID | None = None,
    x_admin_action: str = Header(default=""),
    actor: ActorContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    if x_admin_action != "access" or user_id == actor.user.id:
        raise HTTPException(403, "Cannot perform this access change.")
    user = await db.get(User, user_id, with_for_update=True)
    if not user:
        raise HTTPException(404, "User not found.")
    if site_id is None:
        if change.model_fields_set != {"active"} or change.active is None:
            raise HTTPException(422, "Specify account status.")
        user.active = change.active
    else:
        if change.model_fields_set != {"role"}:
            raise HTTPException(422, "Specify a role or null to remove access.")
        site = await db.get(Site, site_id)
        if not site or not site.active:
            raise HTTPException(404, "Active site not found.")
        row = await db.scalar(select(SiteMembership).filter_by(user_id=user_id, site_id=site_id))
        if change.role is None:
            if row:
                await db.delete(row)
        elif row:
            row.role = change.role
        else:
            db.add(SiteMembership(user_id=user_id, site_id=site_id, role=change.role))
    await db.commit()
    log.info(
        "access_updated",
        actor=str(actor.user.id),
        target=str(user_id),
        site=str(site_id),
        change=change.model_dump(exclude_unset=True),
    )
