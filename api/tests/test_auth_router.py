"""Tests for auth router — login, logout, cookie handling."""
import pytest
from httpx import AsyncClient

from app.services.auth_service import decode_token


@pytest.mark.asyncio
async def test_login_success(unauthed_client: AsyncClient):
    resp = await unauthed_client.post(
        "/api/v1/auth/login",
        json={"username": "testuser", "password": "testpass"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["username"] == "testuser"
    assert data["tenant_name"] == "Test Tenant"

    # Cookie must be set
    assert "yukhub_token" in resp.cookies


@pytest.mark.asyncio
async def test_login_wrong_password(unauthed_client: AsyncClient):
    resp = await unauthed_client.post(
        "/api/v1/auth/login",
        json={"username": "testuser", "password": "wrongpass"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_login_nonexistent_user(unauthed_client: AsyncClient):
    resp = await unauthed_client.post(
        "/api/v1/auth/login",
        json={"username": "nobody", "password": "pass"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_logout(unauthed_client: AsyncClient):
    resp = await unauthed_client.post("/api/v1/auth/logout")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


@pytest.mark.asyncio
async def test_protected_endpoint_without_cookie(unauthed_client: AsyncClient):
    resp = await unauthed_client.get("/api/v1/posts")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_with_valid_cookie(unauthed_client: AsyncClient):
    # First login
    login_resp = await unauthed_client.post(
        "/api/v1/auth/login",
        json={"username": "testuser", "password": "testpass"},
    )
    token = login_resp.cookies.get("yukhub_token")
    assert token is not None

    # Now access protected endpoint with the cookie
    resp = await unauthed_client.get(
        "/api/v1/posts",
        cookies={"yukhub_token": token},
    )
    assert resp.status_code == 200
