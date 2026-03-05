"""Tests for health endpoint and SSE broadcast logic."""
import asyncio

import pytest
from httpx import AsyncClient

from app.routers.posts import _sse_clients, broadcast_new_post


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["db"] == "ok"


class TestSSEBroadcast:
    """Unit tests for the SSE fan-out helper (no HTTP, just the queue logic)."""

    def test_broadcast_to_empty_clients(self):
        _sse_clients.clear()
        # Should not raise
        broadcast_new_post('{"id":1}')

    def test_broadcast_delivers_to_all_queues(self):
        _sse_clients.clear()
        q1: asyncio.Queue = asyncio.Queue()
        q2: asyncio.Queue = asyncio.Queue()
        _sse_clients.add(q1)
        _sse_clients.add(q2)

        broadcast_new_post('{"id":42}')

        assert q1.get_nowait() == '{"id":42}'
        assert q2.get_nowait() == '{"id":42}'

        _sse_clients.clear()

    def test_broadcast_handles_full_queue(self):
        _sse_clients.clear()
        q = asyncio.Queue(maxsize=1)
        q.put_nowait("old")
        _sse_clients.add(q)

        # Should not raise even though queue is full
        broadcast_new_post('{"id":99}')

        # Queue still has old item (new was dropped)
        assert q.get_nowait() == "old"
        _sse_clients.clear()
