"""First-party FastAPI Session Auth + Edge Device API Keys & Multi-Site RBAC."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.hashing import hash_device_key
from app.core.security import decode_session_token
from app.models.entities import EdgeDevice, SiteMembership, User

ALL_ROLES = {"OrgAdmin", "PlantOperator", "QALabVerifier", "DispatchManager"}


@dataclass(frozen=True)
class ActorContext:
    user: User
    memberships: dict[uuid.UUID, str]  # site_id -> role

    @property
    def is_super_admin(self) -> bool:
        return self.user.id == get_settings().super_admin_id

    def role_for_site(self, site_id: uuid.UUID) -> str | None:
        if self.is_super_admin:
            return "OrgAdmin"
        return self.memberships.get(site_id)

    def require_site_role(self, site_id: uuid.UUID, allowed_roles: set[str]) -> str:
        role = self.role_for_site(site_id)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No access to the requested quarry site.",
            )
        if role == "OrgAdmin" or role in allowed_roles:
            return role
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{role}' is not permitted for this action (requires {sorted(allowed_roles)}).",
        )


async def get_current_actor(
    db: AsyncSession = Depends(get_db),
    authorization: str | None = Header(default=None),
    x_dev_user_email: str | None = Header(default=None),
    mineloop_session: str | None = Cookie(default=None),
) -> ActorContext:
    settings = get_settings()
    user_id_claim: uuid.UUID | None = None
    email: str | None = None

    if mineloop_session:
        claims = decode_session_token(mineloop_session)
        user_id_claim = uuid.UUID(claims["sub"])
    elif authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if settings.auth_mode == "dev" and token.startswith("dev:"):
            email = token.split(":", 1)[1].strip().lower()
        else:
            claims = decode_session_token(token)
            user_id_claim = uuid.UUID(claims["sub"])
    elif settings.auth_mode == "dev" and x_dev_user_email:
        email = x_dev_user_email.strip().lower()
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in to continue.",
        )

    stmt = (
        select(User).where(User.id == user_id_claim)
        if user_id_claim is not None
        else select(User).where(User.email == email)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not user.active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user is not provisioned or is inactive in MineLoop CRM.",
        )

    if user.id == settings.super_admin_id and user_id_claim is None:
        raise HTTPException(status_code=403, detail="A signed session is required.")

    rows = (
        await db.execute(select(SiteMembership).where(SiteMembership.user_id == user.id))
    ).scalars().all()
    memberships = {m.site_id: m.role for m in rows}
    return ActorContext(user=user, memberships=memberships)


async def get_edge_device(
    db: AsyncSession = Depends(get_db),
    x_device_key: str | None = Header(default=None),
) -> EdgeDevice:
    if not x_device_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Device-Key header.",
        )
    key_hash = hash_device_key(x_device_key.strip())
    device = (
        await db.execute(
            select(EdgeDevice).where(
                EdgeDevice.api_key_hash == key_hash,
                EdgeDevice.active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked edge device key.",
        )
    device.last_seen_at = datetime.now(UTC)
    await db.commit()
    return device
