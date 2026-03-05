"""Tests for meta router — regions, cargo-types, truck-types."""
import pytest
from httpx import AsyncClient

from app.routers.meta import _cache


@pytest.mark.asyncio
async def test_get_regions(client: AsyncClient):
    _cache.clear()
    resp = await client.get("/api/v1/meta/regions")
    assert resp.status_code == 200
    data = resp.json()
    assert "origin_regions" in data
    assert "dest_regions" in data
    assert isinstance(data["origin_regions"], list)
    assert isinstance(data["dest_regions"], list)
    assert len(data["origin_regions"]) > 0
    assert len(data["dest_regions"]) > 0


@pytest.mark.asyncio
async def test_get_cargo_types(client: AsyncClient):
    _cache.clear()
    resp = await client.get("/api/v1/meta/cargo-types")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert "Cotton" in data
    assert "Electronics" in data


@pytest.mark.asyncio
async def test_get_truck_types(client: AsyncClient):
    _cache.clear()
    resp = await client.get("/api/v1/meta/truck-types")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert "Tent" in data
    assert "Ref" in data


@pytest.mark.asyncio
async def test_meta_caching(client: AsyncClient):
    _cache.clear()

    # First call – populates cache
    resp1 = await client.get("/api/v1/meta/cargo-types")
    assert resp1.status_code == 200

    # Second call – should be served from cache
    resp2 = await client.get("/api/v1/meta/cargo-types")
    assert resp2.status_code == 200
    assert resp1.json() == resp2.json()

    # Cache should have the key
    assert "cargo_types" in _cache
