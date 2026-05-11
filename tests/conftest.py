from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.common import db as db_module
from backend.common.db import Base
from backend.ingestion import models  # noqa: F401 — registers ORM models


TEST_DB_URL = "sqlite+aiosqlite:///:memory:"




@pytest.fixture
async def test_engine():
    engine = create_async_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest.fixture
async def test_client(test_engine) -> AsyncGenerator[AsyncClient, None]:
    """FastAPI test client wired to in-memory SQLite."""
    from backend.api.main import app
    from backend.common.db import get_db

    factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def override_get_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    # Patch module-level engine so lifespan create_all uses test DB
    original_engine = db_module._engine
    original_factory = db_module._session_factory
    db_module._engine = test_engine
    db_module._session_factory = factory

    # Run lifespan startup manually
    from pathlib import Path
    Path("data").mkdir(exist_ok=True)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    db_module._engine = original_engine
    db_module._session_factory = original_factory
