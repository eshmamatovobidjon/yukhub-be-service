"""Tests for posts router — list, single, filters, pagination."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_posts_default(client: AsyncClient):
    resp = await client.get("/api/v1/posts")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert "has_next" in data
    # We seeded 5 active posts
    assert data["total"] == 5
    assert len(data["items"]) == 5
    assert data["page"] == 1
    assert data["has_next"] is False


@pytest.mark.asyncio
async def test_list_posts_pagination(client: AsyncClient):
    resp = await client.get("/api/v1/posts?page=1&page_size=10")
    assert resp.status_code == 200
    data = resp.json()
    assert data["page"] == 1
    assert data["page_size"] == 10


@pytest.mark.asyncio
async def test_list_posts_filter_origin_region(client: AsyncClient):
    resp = await client.get("/api/v1/posts?origin_region=Tashkent")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["origin_region"] == "Tashkent"


@pytest.mark.asyncio
async def test_list_posts_filter_dest_region(client: AsyncClient):
    resp = await client.get("/api/v1/posts?dest_region=Bukhara")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["dest_region"] == "Bukhara"


@pytest.mark.asyncio
async def test_list_posts_filter_cargo_type(client: AsyncClient):
    resp = await client.get("/api/v1/posts?cargo_type=Cotton")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    for item in data["items"]:
        assert item["cargo_type"] == "Cotton"


@pytest.mark.asyncio
async def test_list_posts_filter_truck_type(client: AsyncClient):
    resp = await client.get("/api/v1/posts?truck_type=Tent")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["truck_type"] == "Tent"


@pytest.mark.asyncio
async def test_list_posts_filter_has_phone(client: AsyncClient):
    resp = await client.get("/api/v1/posts?has_phone=true")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    for item in data["items"]:
        assert item["contact_phone"] is not None


@pytest.mark.asyncio
async def test_list_posts_filter_weight_range(client: AsyncClient):
    resp = await client.get("/api/v1/posts?weight_min=2000&weight_max=4000")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert 2000 <= item["cargo_weight_kg"] <= 4000


@pytest.mark.asyncio
async def test_list_posts_filter_price_range(client: AsyncClient):
    resp = await client.get("/api/v1/posts?price_min=1000&price_max=2000")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert 1000 <= item["price_usd"] <= 2000


@pytest.mark.asyncio
async def test_list_posts_sort_price_asc(client: AsyncClient):
    resp = await client.get("/api/v1/posts?sort=price_asc")
    assert resp.status_code == 200
    data = resp.json()
    prices = [i["price_usd"]
              for i in data["items"] if i["price_usd"] is not None]
    assert prices == sorted(prices)


@pytest.mark.asyncio
async def test_list_posts_sort_price_desc(client: AsyncClient):
    resp = await client.get("/api/v1/posts?sort=price_desc")
    assert resp.status_code == 200
    data = resp.json()
    prices = [i["price_usd"]
              for i in data["items"] if i["price_usd"] is not None]
    assert prices == sorted(prices, reverse=True)


@pytest.mark.asyncio
async def test_list_posts_combined_filters(client: AsyncClient):
    resp = await client.get(
        "/api/v1/posts?origin_region=Tashkent&cargo_type=Cotton"
    )
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["origin_region"] == "Tashkent"
        assert item["cargo_type"] == "Cotton"


@pytest.mark.asyncio
async def test_get_post_by_id(client: AsyncClient):
    resp = await client.get("/api/v1/posts/1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == 1


@pytest.mark.asyncio
async def test_get_post_not_found(client: AsyncClient):
    resp = await client.get("/api/v1/posts/99999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_inactive_post_returns_404(client: AsyncClient):
    resp = await client.get("/api/v1/posts/100")
    assert resp.status_code == 404
