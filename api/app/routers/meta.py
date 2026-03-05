import logging
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select, distinct
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_current_user, get_db
from app.models.cargo_post import CargoPost
from app.schemas.auth import CurrentUser

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/meta", tags=["meta"])

# Simple in-memory cache
_cache: dict[str, tuple[float, Any]] = {}
CACHE_TTL_SECONDS = 600  # 10 minutes


def _get_cached(key: str) -> Any | None:
    if key in _cache:
        ts, data = _cache[key]
        if (datetime.now(timezone.utc).timestamp() - ts) < CACHE_TTL_SECONDS:
            return data
        del _cache[key]
    return None


def _set_cached(key: str, data: Any) -> None:
    _cache[key] = (datetime.now(timezone.utc).timestamp(), data)


@router.get("/regions")
async def get_regions(
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    cached = _get_cached("regions")
    if cached is not None:
        return cached

    origin_q = await db.execute(
        select(distinct(CargoPost.origin_region))
        .where(CargoPost.is_active == True, CargoPost.origin_region.is_not(None))  # noqa: E712
        .order_by(CargoPost.origin_region)
    )
    dest_q = await db.execute(
        select(distinct(CargoPost.dest_region))
        .where(CargoPost.is_active == True, CargoPost.dest_region.is_not(None))  # noqa: E712
        .order_by(CargoPost.dest_region)
    )

    result = {
        "origin_regions": origin_q.scalars().all(),
        "dest_regions": dest_q.scalars().all(),
    }
    _set_cached("regions", result)
    return result


@router.get("/cargo-types")
async def get_cargo_types(
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    cached = _get_cached("cargo_types")
    if cached is not None:
        return cached

    rows = await db.execute(
        select(distinct(CargoPost.cargo_type))
        .where(CargoPost.is_active == True, CargoPost.cargo_type.is_not(None))  # noqa: E712
        .order_by(CargoPost.cargo_type)
    )
    result = rows.scalars().all()
    _set_cached("cargo_types", result)
    return result


@router.get("/truck-types")
async def get_truck_types(
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    cached = _get_cached("truck_types")
    if cached is not None:
        return cached

    rows = await db.execute(
        select(distinct(CargoPost.truck_type))
        .where(CargoPost.is_active == True, CargoPost.truck_type.is_not(None))  # noqa: E712
        .order_by(CargoPost.truck_type)
    )
    result = rows.scalars().all()
    _set_cached("truck_types", result)
    return result
