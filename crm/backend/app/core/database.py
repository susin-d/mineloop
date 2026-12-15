from __future__ import annotations

import os
from collections.abc import AsyncIterator
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


def build_engine(database_url: str | None = None) -> AsyncEngine:
    url = database_url or get_settings().database_url
    kwargs: dict = {"echo": False, "future": True}
    if url.startswith("postgresql+asyncpg://"):
        # Neon pooled endpoints handle connection pooling via PgBouncer;
        # disable statement cache to remain compatible with transaction pooling.
        kwargs["poolclass"] = NullPool
        kwargs["connect_args"] = {"statement_cache_size": 0}
    return create_async_engine(url, **kwargs)


@lru_cache(maxsize=1)
def session_factory() -> async_sessionmaker[AsyncSession]:
    # Never use a local development database on a serverless deployment.
    url = get_settings().database_url
    if os.getenv("VERCEL") and url.startswith("sqlite"):
        raise HTTPException(status_code=503, detail="Database unavailable")
    return async_sessionmaker(bind=build_engine(url), expire_on_commit=False, autoflush=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    factory = session_factory()
    async with factory() as session:
        yield session
