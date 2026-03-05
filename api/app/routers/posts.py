from __future__ import annotations

import asyncio
import json
import logging
from typing import Set

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db
from app.schemas.auth import CurrentUser
from app.schemas.posts import CargoPostOut, PostsPage, PostsQuery
from app.services.posts_service import get_post_by_id, query_posts

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/posts", tags=["posts"])

# ---------------------------------------------------------------------------
# SSE fan-out registry
# ---------------------------------------------------------------------------
_sse_clients: Set[asyncio.Queue] = set()


def broadcast_new_post(payload: str) -> None:
    """Called by the pg_notify listener. Puts payload into every client queue."""
    for q in list(_sse_clients):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            logger.warning("SSE client queue full – dropping event")


# ---------------------------------------------------------------------------
# SSE Stream  (registered BEFORE /{post_id} to avoid route conflicts)
# ---------------------------------------------------------------------------
@router.get("/stream")
async def stream_posts(
    _: CurrentUser = Depends(get_current_user),
):
    queue: asyncio.Queue = asyncio.Queue(maxsize=256)
    _sse_clients.add(queue)

    async def event_generator():
        try:
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=25)
                    yield f"event: new_post\ndata: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            _sse_clients.discard(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Posts list
# ---------------------------------------------------------------------------
@router.get("", response_model=PostsPage)
async def list_posts(
    q: PostsQuery = Depends(),
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    return await query_posts(db, q)


# ---------------------------------------------------------------------------
# Single post
# ---------------------------------------------------------------------------
@router.get("/{post_id}", response_model=CargoPostOut)
async def get_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    post = await get_post_by_id(db, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return post
