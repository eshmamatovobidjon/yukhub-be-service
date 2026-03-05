from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db
from app.models.user import SavedSearch
from app.schemas.auth import CurrentUser
from app.schemas.saved_search import SavedSearchCreate, SavedSearchOut

router = APIRouter(prefix="/api/v1/saved-searches", tags=["saved-searches"])


@router.get("", response_model=list[SavedSearchOut])
async def list_saved(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(
        select(SavedSearch)
        .where(SavedSearch.user_id == user.id)
        .order_by(SavedSearch.created_at.desc())
    )
    return result.scalars().all()


@router.post("", response_model=SavedSearchOut, status_code=201)
async def create_saved(
    body: SavedSearchCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    count = await db.scalar(
        select(func.count()).where(SavedSearch.user_id == user.id)
    )
    if (count or 0) >= 20:
        raise HTTPException(
            status_code=422, detail="Maximum 20 saved searches per user"
        )

    search = SavedSearch(
        user_id=user.id,
        name=body.name,
        filters=body.filters,
        created_at=datetime.now(timezone.utc),
    )
    db.add(search)
    await db.commit()
    await db.refresh(search)
    return search


@router.delete("/{search_id}", status_code=204)
async def delete_saved(
    search_id: int,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(
        select(SavedSearch).where(SavedSearch.id == search_id)
    )
    search = result.scalar_one_or_none()
    if not search:
        raise HTTPException(status_code=404, detail="Not found")
    if search.user_id != user.id:
        raise HTTPException(status_code=403, detail="Forbidden")
    await db.delete(search)
    await db.commit()
