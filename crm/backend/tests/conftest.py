from __future__ import annotations

import os
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Enable dev header auth strictly for tests
os.environ["CRM_AUTH_MODE"] = "dev"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from app.models.entities import (
    Base,
    ProductLine,
    Site,
    SiteMembership,
    SiteNotificationConfig,
    User,
)


@dataclass
class SeedData:
    site_a: Site
    site_b: Site
    admin: User
    operator: User
    qa_verifier: User
    dispatcher: User
    site_b_operator: User
    cement_line: ProductLine
    geopolymer_line: ProductLine


@pytest_asyncio.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def seeded(db_session: AsyncSession) -> SeedData:
    site_a = Site(site_code="TN01", name="Quarry Alpha", district="Krishnagiri", state="Tamil Nadu")
    site_b = Site(site_code="KA02", name="Quarry Beta", district="Kolar", state="Karnataka")
    db_session.add_all([site_a, site_b])
    await db_session.flush()

    db_session.add_all(
        [
            SiteNotificationConfig(
                site_id=site_a.id,
                operator_alert_phones=["+919000000001"],
                sms_enabled=True,
                whatsapp_mode="wa_me",
            ),
            SiteNotificationConfig(site_id=site_b.id, sms_enabled=False, whatsapp_mode="wa_me"),
        ]
    )

    admin = User(
        auth_user_id="auth-admin",
        email="admin@mineloop.example",
        full_name="Org Admin",
        is_org_admin=True,
    )
    operator = User(
        auth_user_id="auth-op",
        email="operator@mineloop.example",
        full_name="Plant Operator",
    )
    qa = User(
        auth_user_id="auth-qa",
        email="qa@mineloop.example",
        full_name="QA Verifier",
    )
    dispatcher = User(
        auth_user_id="auth-disp",
        email="dispatch@mineloop.example",
        full_name="Dispatch Manager",
    )
    site_b_op = User(
        auth_user_id="auth-op-b",
        email="operator-b@mineloop.example",
        full_name="Site B Operator",
    )
    db_session.add_all([admin, operator, qa, dispatcher, site_b_op])
    await db_session.flush()

    db_session.add_all(
        [
            SiteMembership(site_id=site_a.id, user_id=admin.id, role="OrgAdmin"),
            SiteMembership(site_id=site_a.id, user_id=operator.id, role="PlantOperator"),
            SiteMembership(site_id=site_a.id, user_id=qa.id, role="QALabVerifier"),
            SiteMembership(site_id=site_a.id, user_id=dispatcher.id, role="DispatchManager"),
            SiteMembership(site_id=site_b.id, user_id=site_b_op.id, role="PlantOperator"),
        ]
    )

    cement_line = ProductLine(
        site_id=site_a.id,
        code="C",
        binder_type="cement",
        name="OPC Cement Line",
        trial_proof_ref="PRF-001",
    )
    geopolymer_line = ProductLine(
        site_id=site_a.id,
        code="G",
        binder_type="geopolymer",
        name="Geopolymer Line",
        trial_proof_ref="PRF-002",
    )
    db_session.add_all([cement_line, geopolymer_line])
    await db_session.commit()

    return SeedData(
        site_a=site_a,
        site_b=site_b,
        admin=admin,
        operator=operator,
        qa_verifier=qa,
        dispatcher=dispatcher,
        site_b_operator=site_b_op,
        cement_line=cement_line,
        geopolymer_line=geopolymer_line,
    )


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    get_settings.cache_clear()
    app = create_app()

    async def _override_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


def as_user(email: str) -> dict[str, str]:
    return {"X-Dev-User-Email": email}
