"""
Shared pytest fixtures for YukHub API tests.

All tests use an in-memory SQLite database via the async SQLAlchemy engine,
with the real FastAPI app's dependency overrides injecting the test session.
For PostgreSQL-specific features (TSVECTOR, GIN) the tests simply skip those
code paths — they are tested indirectly in integration/e2e.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Numeric, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.database import Base
from app.dependencies import get_current_user, get_db
from app.main import app
from app.models.cargo_post import CargoPost
from app.models.user import SavedSearch, Tenant, User
from app.schemas.auth import CurrentUser
from app.services.auth_service import hash_password

# ---------------------------------------------------------------------------
# Override settings for tests
# ---------------------------------------------------------------------------
settings.JWT_SECRET = "test-secret-key-at-least-32-characters"
settings.ADMIN_KEY = "test-admin-key"
settings.POSTS_WINDOW_DAYS = 15

# ---------------------------------------------------------------------------
# Async SQLite engine (aiosqlite)
# ---------------------------------------------------------------------------
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionFactory = async_sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create all tables, yield a session, then drop everything."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with TestSessionFactory() as session:
        yield session
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def seeded_db(db_session: AsyncSession) -> AsyncSession:
    """Seed the test database with a tenant, user, and some cargo posts."""
    tenant = Tenant(
        id=1, name="Test Tenant", created_at=datetime.now(timezone.utc)
    )
    db_session.add(tenant)

    user = User(
        id=1,
        tenant_id=1,
        username="testuser",
        password_hash=hash_password("testpass"),
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(user)

    # Add cargo posts
    for i in range(1, 6):
        db_session.add(
            CargoPost(
                id=i,
                tg_message_id=1000 + i,
                tg_group_name="test_group",
                original_text=f"Cargo post {i}",
                posted_at=datetime.now(timezone.utc),
                origin_region="Tashkent" if i % 2 == 0 else "Samarkand",
                dest_region="Bukhara" if i % 2 == 0 else "Fergana",
                cargo_type="Cotton" if i <= 3 else "Electronics",
                cargo_weight_kg=1000 * i,
                price_usd=500 * i,
                truck_type="Tent" if i % 2 == 0 else "Ref",
                contact_phone="+998901234567" if i <= 3 else None,
                parse_confidence=0.95,
                is_active=True,
            )
        )

    # Add one inactive post
    db_session.add(
        CargoPost(
            id=100,
            tg_message_id=9999,
            tg_group_name="test_group",
            original_text="Inactive post",
            posted_at=datetime.now(timezone.utc),
            is_active=False,
            parse_confidence=0.5,
        )
    )

    await db_session.commit()
    return db_session


def _fake_current_user() -> CurrentUser:
    return CurrentUser(
        id=1, username="testuser", tenant_id=1, tenant_name="Test Tenant"
    )


@pytest_asyncio.fixture(scope="function")
async def client(seeded_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """HTTP test client with dependency overrides."""

    async def _override_get_db():
        yield seeded_db

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _fake_current_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def unauthed_client(seeded_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """HTTP test client WITHOUT auth overrides (for testing auth logic)."""

    async def _override_get_db():
        yield seeded_db

    app.dependency_overrides[get_db] = _override_get_db
    # Do NOT override get_current_user — so auth is actually checked

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
