"""Tests for admin router — user/tenant management."""
import pytest
from httpx import AsyncClient

from app.config import settings

ADMIN_HEADERS = {"X-Admin-Key": settings.ADMIN_KEY}


@pytest.mark.asyncio
async def test_create_tenant(client: AsyncClient):
    resp = await client.post(
        "/api/v1/admin/tenants",
        json={"name": "NewCorp"},
        headers=ADMIN_HEADERS,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "NewCorp"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_tenant_without_admin_key(client: AsyncClient):
    resp = await client.post(
        "/api/v1/admin/tenants",
        json={"name": "BadCorp"},
    )
    assert resp.status_code == 422  # missing header


@pytest.mark.asyncio
async def test_create_tenant_wrong_admin_key(client: AsyncClient):
    resp = await client.post(
        "/api/v1/admin/tenants",
        json={"name": "BadCorp"},
        headers={"X-Admin-Key": "wrong-key"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_create_user(client: AsyncClient):
    resp = await client.post(
        "/api/v1/admin/users",
        json={"username": "newuser", "password": "newpass123", "tenant_id": 1},
        headers=ADMIN_HEADERS,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["username"] == "newuser"
    assert data["tenant_id"] == 1
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_create_user_nonexistent_tenant(client: AsyncClient):
    resp = await client.post(
        "/api/v1/admin/users",
        json={"username": "orphan", "password": "pass", "tenant_id": 999},
        headers=ADMIN_HEADERS,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_users(client: AsyncClient):
    resp = await client.get("/api/v1/admin/users", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1  # at least the seeded user


@pytest.mark.asyncio
async def test_delete_user(client: AsyncClient):
    # Create a user to delete
    create_resp = await client.post(
        "/api/v1/admin/users",
        json={"username": "todelete", "password": "pass", "tenant_id": 1},
        headers=ADMIN_HEADERS,
    )
    user_id = create_resp.json()["id"]

    # Delete
    del_resp = await client.delete(
        f"/api/v1/admin/users/{user_id}", headers=ADMIN_HEADERS
    )
    assert del_resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_nonexistent_user(client: AsyncClient):
    resp = await client.delete(
        "/api/v1/admin/users/99999", headers=ADMIN_HEADERS
    )
    assert resp.status_code == 404
