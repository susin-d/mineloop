"""First-party FastAPI Authentication Endpoints (PBKDF2 + HttpOnly JWT cookies)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ActorContext, get_current_actor
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    auth_rate_limiter,
    create_session_token,
    hash_password,
    verify_password,
)
from app.models.entities import (
    ProductLine,
    Site,
    SiteMembership,
    SiteNotificationConfig,
    User,
)
from app.schemas.crm import RoleType

router = APIRouter(prefix="/auth", tags=["auth"])


class SignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=10, max_length=128)
    role: RoleType = "PlantOperator"
    site_code: str | None = Field(default=None, pattern=r"^[A-Z0-9]{2,12}$")
    site_name: str | None = Field(default=None, min_length=2, max_length=120)
    district: str | None = Field(default=None, min_length=2, max_length=80)
    state: str | None = Field(default=None, min_length=2, max_length=80)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class AuthUserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_org_admin: bool
    is_super_admin: bool
    memberships: dict[str, str]


class AuthResponse(BaseModel):
    user: AuthUserOut


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


@router.post(
    "/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limiter)],
)
async def signup(
    payload: SignupRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    email_norm = payload.email.strip().lower()
    if "@" not in email_norm or "." not in email_norm.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Enter a valid work email address.")

    existing = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    if payload.site_code and await db.scalar(select(Site.id).where(Site.site_code == payload.site_code)):
        raise HTTPException(
            409, "Site already exists. Register without a site and request access."
        )

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_org_admin=False,
    )
    db.add(user)
    await db.flush()

    memberships: dict[str, str] = {}
    target_site: Site | None = None
    if payload.site_code:
        target_site = Site(
            site_code=payload.site_code,
            name=payload.site_name or f"Quarry {payload.site_code}",
            district=payload.district or "Unassigned",
            state=payload.state or "India",
        )
        db.add(target_site)
        await db.flush()
        db.add(SiteNotificationConfig(site_id=target_site.id))
        db.add_all(
            [
                ProductLine(
                    site_id=target_site.id,
                    code="C",
                    binder_type="cement",
                    name="OPC Cement Line",
                ),
                ProductLine(
                    site_id=target_site.id,
                    code="G",
                    binder_type="geopolymer",
                    name="Geopolymer Line",
                ),
            ]
        )
    if target_site is not None:
        assigned_role = payload.role
        db.add(SiteMembership(site_id=target_site.id, user_id=user.id, role=assigned_role))
        memberships[str(target_site.id)] = assigned_role

    await db.commit()
    token = create_session_token(user_id=str(user.id), email=user.email)
    _set_session_cookie(response, token)

    return AuthResponse(
        user=AuthUserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_org_admin="OrgAdmin" in memberships.values(),
            is_super_admin=user.id == get_settings().super_admin_id,
            memberships=memberships,
        )
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(auth_rate_limiter)],
)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    email_norm = payload.email.strip().lower()
    user = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if user is None or not user.active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    rows = (
        await db.execute(select(SiteMembership).where(SiteMembership.user_id == user.id))
    ).scalars().all()
    memberships = {str(m.site_id): m.role for m in rows}

    token = create_session_token(user_id=str(user.id), email=user.email)
    _set_session_cookie(response, token)

    return AuthResponse(
        user=AuthUserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            is_org_admin="OrgAdmin" in memberships.values(),
            is_super_admin=user.id == get_settings().super_admin_id,
            memberships=memberships,
        )
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(response: Response) -> dict[str, str]:
    settings = get_settings()
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"status": "signed_out"}


@router.get("/me", response_model=AuthResponse)
async def me(actor: ActorContext = Depends(get_current_actor)) -> AuthResponse:
    return AuthResponse(
        user=AuthUserOut(
            id=actor.user.id,
            email=actor.user.email,
            full_name=actor.user.full_name,
            is_org_admin="OrgAdmin" in actor.memberships.values(),
            is_super_admin=actor.is_super_admin,
            memberships={str(k): v for k, v in actor.memberships.items()},
        )
    )
