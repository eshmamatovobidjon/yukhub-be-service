"""Tests for saved searches router — CRUD operations."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_saved_searches_empty(client: AsyncClient):
    resp = await client.get("/api/v1/saved-searches")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_saved_search(client: AsyncClient):
    resp = await client.post(
        "/api/v1/saved-searches",
        json={
            "name": "My first search",
            "filters": {"origin_region": "Tashkent", "cargo_type": "Cotton"},
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My first search"
    assert data["filters"]["origin_region"] == "Tashkent"
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_list_saved_searches_after_create(client: AsyncClient):
    # Create one
    await client.post(
        "/api/v1/saved-searches",
        json={"name": "Search A", "filters": {"cargo_type": "Cotton"}},
    )
    resp = await client.get("/api/v1/saved-searches")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Search A"


@pytest.mark.asyncio
async def test_delete_saved_search(client: AsyncClient):
    # Create
    create_resp = await client.post(
        "/api/v1/saved-searches",
        json={"name": "To Delete", "filters": {}},
    )
    search_id = create_resp.json()["id"]

    # Delete
    del_resp = await client.delete(f"/api/v1/saved-searches/{search_id}")
    assert del_resp.status_code == 204

    # Verify gone
    list_resp = await client.get("/api/v1/saved-searches")
    assert len(list_resp.json()) == 0


@pytest.mark.asyncio
async def test_delete_nonexistent_saved_search(client: AsyncClient):
    resp = await client.delete("/api/v1/saved-searches/999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_max_saved_searches_limit(client: AsyncClient):
    # Create 20 searches
    for i in range(20):
        resp = await client.post(
            "/api/v1/saved-searches",
            json={"name": f"Search {i}", "filters": {"page": i}},
        )
        assert resp.status_code == 201

    # 21st should fail
    resp = await client.post(
        "/api/v1/saved-searches",
        json={"name": "One too many", "filters": {}},
    )
    assert resp.status_code == 422
    assert "Maximum 20" in resp.json()["detail"]
