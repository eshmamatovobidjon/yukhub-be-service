from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.cargo_post import CargoPost
from app.schemas.posts import PostsPage, PostsQuery

SORT_MAP = {
    "posted_at_desc": CargoPost.posted_at.desc(),
    "posted_at_asc": CargoPost.posted_at.asc(),
    "price_asc": CargoPost.price_usd.asc().nulls_last(),
    "price_desc": CargoPost.price_usd.desc().nulls_last(),
    "weight_desc": CargoPost.cargo_weight_kg.desc().nulls_last(),
}


async def query_posts(db: AsyncSession, q: PostsQuery) -> PostsPage:
    cutoff = datetime.now(timezone.utc) - \
        timedelta(days=settings.POSTS_WINDOW_DAYS)

    base = (
        select(CargoPost)
        .where(CargoPost.is_active == True)  # noqa: E712
        .where(CargoPost.posted_at >= cutoff)
    )

    # --- Apply filters ---
    if q.search:
        base = base.where(
            CargoPost.search_vector.op("@@")(
                func.websearch_to_tsquery("russian", q.search)
            )
        )
    if q.origin_region:
        regions = [r.strip() for r in q.origin_region.split(",")]
        base = base.where(CargoPost.origin_region.in_(regions))
    if q.dest_region:
        regions = [r.strip() for r in q.dest_region.split(",")]
        base = base.where(CargoPost.dest_region.in_(regions))
    if q.cargo_type:
        types = [t.strip() for t in q.cargo_type.split(",")]
        base = base.where(CargoPost.cargo_type.in_(types))
    if q.truck_type:
        types = [t.strip() for t in q.truck_type.split(",")]
        base = base.where(CargoPost.truck_type.in_(types))
    if q.date_from:
        dt_from = datetime.strptime(
            q.date_from, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        base = base.where(CargoPost.posted_at >= dt_from)
    if q.date_to:
        dt_to = datetime.strptime(q.date_to, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, tzinfo=timezone.utc
        )
        base = base.where(CargoPost.posted_at <= dt_to)
    if q.weight_min is not None:
        base = base.where(CargoPost.cargo_weight_kg >= q.weight_min)
    if q.weight_max is not None:
        base = base.where(CargoPost.cargo_weight_kg <= q.weight_max)
    if q.price_min is not None:
        base = base.where(CargoPost.price_usd >= q.price_min)
    if q.price_max is not None:
        base = base.where(CargoPost.price_usd <= q.price_max)
    if q.has_phone:
        base = base.where(CargoPost.contact_phone.is_not(None))

    # --- Count ---
    count_q = select(func.count()).select_from(base.subquery())
    total = await db.scalar(count_q) or 0

    # --- Paginate ---
    offset = (q.page - 1) * q.page_size
    sort_clause = SORT_MAP.get(q.sort.value, CargoPost.posted_at.desc())
    data_q = base.order_by(sort_clause).limit(q.page_size).offset(offset)
    result = await db.execute(data_q)
    items = result.scalars().all()

    return PostsPage(
        items=items,
        total=total,
        page=q.page,
        page_size=q.page_size,
        has_next=(offset + len(items)) < total,
    )


async def get_post_by_id(db: AsyncSession, post_id: int) -> CargoPost | None:
    result = await db.execute(
        select(CargoPost).where(
            CargoPost.id == post_id,
            CargoPost.is_active == True,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()
