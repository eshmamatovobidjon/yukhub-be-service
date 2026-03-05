# YukHub — Backend Low Level Design (LLD)

## 1. Project Structure

```
api/
├── app/
│   ├── main.py               # FastAPI app factory, middleware, routers
│   ├── config.py             # pydantic-settings config
│   ├── database.py           # SQLAlchemy async engine + session
│   ├── dependencies.py       # get_current_user, get_db
│   ├── models/
│   │   ├── cargo_post.py     # SQLAlchemy ORM model (read-only)
│   │   ├── user.py
│   │   ├── tenant.py
│   │   └── saved_search.py
│   ├── schemas/
│   │   ├── auth.py           # LoginRequest, LoginResponse
│   │   ├── posts.py          # CargoPostOut, PostsPage, PostsQuery
│   │   ├── saved_search.py   # SavedSearchOut, SavedSearchCreate
│   │   └── admin.py          # UserCreate, TenantCreate
│   ├── routers/
│   │   ├── auth.py
│   │   ├── posts.py
│   │   ├── meta.py
│   │   ├── saved_searches.py
│   │   └── admin.py
│   └── services/
│       ├── auth_service.py   # JWT issue/verify, password hash
│       └── posts_service.py  # Query builder
├── migrations/
│   └── 001_add_users_tenants_saved_searches.sql
├── Dockerfile
└── requirements.txt
```

---

## 2. Configuration

```python
# app/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET: str
    JWT_EXPIRE_HOURS: int = 8
    POSTS_WINDOW_DAYS: int = 15
    CORS_ORIGIN: str = "http://localhost:5173"
    ADMIN_KEY: str
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"

settings = Settings()
```

---

## 3. SQLAlchemy Models

```python
# app/models/user.py
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Boolean, ForeignKey, DateTime
from datetime import datetime
from app.database import Base

class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    users: Mapped[list["User"]] = relationship(back_populates="tenant")

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tenant: Mapped[Tenant] = relationship(back_populates="users")
    saved_searches: Mapped[list["SavedSearch"]] = relationship(back_populates="user")

class SavedSearch(Base):
    __tablename__ = "saved_searches"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(128))
    filters: Mapped[dict] = mapped_column()  # JSONB
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship(back_populates="saved_searches")
```

---

## 4. Pydantic Schemas

### 4.1 Auth

```python
# app/schemas/auth.py
from pydantic import BaseModel

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    username: str
    tenant_name: str

class CurrentUser(BaseModel):
    id: int
    username: str
    tenant_id: int
    tenant_name: str
```

### 4.2 Posts

```python
# app/schemas/posts.py
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum

class SortOption(str, Enum):
    posted_at_desc = "posted_at_desc"
    posted_at_asc  = "posted_at_asc"
    price_asc      = "price_asc"
    price_desc     = "price_desc"
    weight_desc    = "weight_desc"

class PostsQuery(BaseModel):
    search:         Optional[str]   = None
    origin_region:  Optional[str]   = None   # comma-separated
    dest_region:    Optional[str]   = None
    cargo_type:     Optional[str]   = None
    truck_type:     Optional[str]   = None
    date_from:      Optional[str]   = None   # YYYY-MM-DD
    date_to:        Optional[str]   = None
    weight_min:     Optional[float] = None
    weight_max:     Optional[float] = None
    price_min:      Optional[float] = None
    price_max:      Optional[float] = None
    has_phone:      Optional[bool]  = None
    sort:           SortOption      = SortOption.posted_at_desc
    page:           int             = Field(1, ge=1)
    page_size:      int             = Field(30, ge=10, le=100)

class CargoPostOut(BaseModel):
    id:               int
    tg_message_id:    int
    tg_group_name:    str
    original_text:    str
    posted_at:        datetime
    origin_raw:       Optional[str]
    origin_region:    Optional[str]
    dest_raw:         Optional[str]
    dest_region:      Optional[str]
    dest_country:     Optional[str]
    cargo_type:       Optional[str]
    cargo_weight_kg:  Optional[float]
    cargo_volume_m3:  Optional[float]
    truck_type:       Optional[str]
    truck_tonnage:    Optional[float]
    pickup_date:      Optional[datetime]
    contact_phone:    Optional[str]
    price_raw:        Optional[str]
    price_usd:        Optional[float]
    parse_confidence: float

    model_config = {"from_attributes": True}

class PostsPage(BaseModel):
    items:     list[CargoPostOut]
    total:     int
    page:      int
    page_size: int
    has_next:  bool
```

### 4.3 Saved Searches

```python
# app/schemas/saved_search.py
from pydantic import BaseModel
from datetime import datetime
from typing import Any

class SavedSearchCreate(BaseModel):
    name: str
    filters: dict[str, Any]   # FilterState JSON from frontend

class SavedSearchOut(BaseModel):
    id:         int
    name:       str
    filters:    dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
```

---

## 5. Router Implementations

### 5.1 Auth Router

```python
# app/routers/auth.py
from fastapi import APIRouter, Response, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.dependencies import get_db
from app.services.auth_service import verify_password, create_token
from app.schemas.auth import LoginRequest, LoginResponse
from app.models.user import User
from sqlalchemy import select

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User).where(User.username == body.username, User.is_active == True)
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    tenant = await user.awaitable_attrs.tenant
    token = create_token(user.id, user.username, tenant.id, tenant.name)

    response.set_cookie(
        key="yukhub_token",
        value=token,
        httponly=True,
        secure=True,
        samesite="strict",
        max_age=settings.JWT_EXPIRE_HOURS * 3600,
        path="/",
    )
    return LoginResponse(username=user.username, tenant_name=tenant.name)

@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("yukhub_token", path="/")
    return {"ok": True}
```

### 5.2 Posts Router

```python
# app/routers/posts.py
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.dependencies import get_db, get_current_user
from app.services.posts_service import query_posts, get_post_by_id
from app.schemas.posts import PostsQuery, PostsPage, CargoPostOut
from app.schemas.auth import CurrentUser

router = APIRouter(prefix="/api/v1/posts", tags=["posts"])

@router.get("", response_model=PostsPage)
async def list_posts(
    q: PostsQuery = Depends(),
    db: AsyncSession = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    return await query_posts(db, q)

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
```

### 5.3 SSE Stream Router

```python
# app/routers/posts.py  (additions)
import asyncio
import json
from fastapi.responses import StreamingResponse

# Module-level fan-out registry — all active SSE client queues
_sse_clients: set[asyncio.Queue] = set()


def broadcast_new_post(payload: str) -> None:
    """Called by the pg_notify listener. Puts payload into every client queue."""
    for q in list(_sse_clients):
        q.put_nowait(payload)


@router.get("/stream")
async def stream_posts(
    _: CurrentUser = Depends(get_current_user),   # enforces JWT auth
):
    queue: asyncio.Queue = asyncio.Queue()
    _sse_clients.add(queue)

    async def event_generator():
        try:
            while True:
                try:
                    # Wait for a new post or send keep-alive after 25s
                    payload = await asyncio.wait_for(queue.get(), timeout=25)
                    yield f"event: new_post\ndata: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"   # keep-alive — prevents proxy timeout
        finally:
            _sse_clients.discard(queue)  # clean up on disconnect

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # disables Nginx buffering
        },
    )
```

```python
# app/routers/saved_searches.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.dependencies import get_db, get_current_user
from app.models.user import SavedSearch
from app.schemas.saved_search import SavedSearchCreate, SavedSearchOut
from app.schemas.auth import CurrentUser
from datetime import datetime, timezone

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
    if count >= 20:
        raise HTTPException(status_code=422, detail="Maximum 20 saved searches per user")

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
```

---

---

## 6. PostgreSQL NOTIFY Listener (Startup Task)

```python
# app/notify_listener.py
import asyncpg
import asyncio
import logging
from app.config import settings

logger = logging.getLogger(__name__)

async def start_listener(broadcast_fn):
    """
    Runs as a background asyncio task for the lifetime of the API process.
    Connects via asyncpg (separate from the SQLAlchemy pool),
    LISTENs on 'new_cargo_post', and calls broadcast_fn(payload) on each NOTIFY.
    Reconnects automatically on failure.
    """
    while True:
        try:
            conn = await asyncpg.connect(settings.DATABASE_URL_SYNC)
            logger.info("pg_notify listener connected")
            await conn.add_listener(
                "new_cargo_post",
                lambda conn, pid, channel, payload: broadcast_fn(payload)
            )
            while not conn.is_closed():
                await asyncio.sleep(5)
        except Exception as e:
            logger.error(f"pg_notify listener error: {e}. Reconnecting in 5s...")
            await asyncio.sleep(5)
```

Register in `main.py` via lifespan:

```python
# app/main.py
from contextlib import asynccontextmanager
from app.notify_listener import start_listener
from app.routers.posts import broadcast_new_post

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(start_listener(broadcast_new_post))
    yield
    task.cancel()

app = FastAPI(title="YukHub API", version="1.0.0", lifespan=lifespan)
```

Add `DATABASE_URL_SYNC` property to config (asyncpg needs plain `postgresql://`):

```python
@property
def DATABASE_URL_SYNC(self) -> str:
    return self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
```

---

## 7. Collector NOTIFY Integration

Add to the existing enrichment worker in the collector, after commit:

```python
import json
from sqlalchemy import text

# After post.is_active = True + await db.commit()
# Only fires for active (real cargo) posts

post_json = json.dumps({
    "id": post.id,
    "tg_message_id": post.tg_message_id,
    "tg_group_name": post.tg_group_name,
    "original_text": post.original_text,
    "posted_at": post.posted_at.isoformat(),
    "origin_raw": post.origin_raw,
    "origin_region": post.origin_region,
    "dest_raw": post.dest_raw,
    "dest_region": post.dest_region,
    "dest_country": post.dest_country,
    "cargo_type": post.cargo_type,
    "cargo_weight_kg": float(post.cargo_weight_kg) if post.cargo_weight_kg else None,
    "cargo_volume_m3": float(post.cargo_volume_m3) if post.cargo_volume_m3 else None,
    "truck_type": post.truck_type,
    "truck_tonnage": float(post.truck_tonnage) if post.truck_tonnage else None,
    "pickup_date": post.pickup_date.isoformat() if post.pickup_date else None,
    "contact_phone": post.contact_phone,
    "price_raw": post.price_raw,
    "price_usd": float(post.price_usd) if post.price_usd else None,
    "parse_confidence": float(post.parse_confidence),
})

await db.execute(
    text("SELECT pg_notify('new_cargo_post', :payload)"),
    {"payload": post_json}
)
await db.commit()
```

`pg_notify` payload max is 8000 bytes — a full post JSON is well under this limit.

---

## 8. Posts Query Service

```python
# app/services/posts_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from app.models.cargo_post import CargoPost
from app.schemas.posts import PostsQuery, PostsPage
from app.config import settings
from datetime import datetime, timedelta, timezone

SORT_MAP = {
    "posted_at_desc": CargoPost.posted_at.desc(),
    "posted_at_asc":  CargoPost.posted_at.asc(),
    "price_asc":      CargoPost.price_usd.asc().nulls_last(),
    "price_desc":     CargoPost.price_usd.desc().nulls_last(),
    "weight_desc":    CargoPost.cargo_weight_kg.desc().nulls_last(),
}

async def query_posts(db: AsyncSession, q: PostsQuery) -> PostsPage:
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.POSTS_WINDOW_DAYS)

    base = (
        select(CargoPost)
        .where(CargoPost.is_active == True)
        .where(CargoPost.posted_at >= cutoff)
    )

    # --- Apply filters ---
    if q.search:
        base = base.where(
            CargoPost.search_vector.op("@@")(func.websearch_to_tsquery("russian", q.search))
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
        base = base.where(CargoPost.posted_at >= q.date_from)
    if q.date_to:
        base = base.where(CargoPost.posted_at <= q.date_to + " 23:59:59")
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
    total = await db.scalar(count_q)

    # --- Paginate ---
    offset = (q.page - 1) * q.page_size
    data_q = (
        base
        .order_by(SORT_MAP[q.sort])
        .limit(q.page_size)
        .offset(offset)
    )
    result = await db.execute(data_q)
    items = result.scalars().all()

    return PostsPage(
        items=items,
        total=total,
        page=q.page,
        page_size=q.page_size,
        has_next=(offset + len(items)) < total,
    )
```

---

## 9. Auth Service

```python
# app/services/auth_service.py
from passlib.context import CryptContext
from jose import jwt, JWTError
from datetime import datetime, timedelta, timezone
from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)

def create_token(user_id: int, username: str, tenant_id: int, tenant_name: str) -> str:
    payload = {
        "sub": username,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "tenant_name": tenant_name,
        "exp": datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")

def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
```

---

## 10. Dependency: get_current_user

```python
# app/dependencies.py
from fastapi import Request, HTTPException, Depends
from jose import JWTError
from app.services.auth_service import decode_token
from app.schemas.auth import CurrentUser

def get_current_user(request: Request) -> CurrentUser:
    token = request.cookies.get("yukhub_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return CurrentUser(
        id=payload["user_id"],
        username=payload["sub"],
        tenant_id=payload["tenant_id"],
        tenant_name=payload["tenant_name"],
    )
```

---

## 11. Main Application

```python
# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import auth, posts, meta, saved_searches, admin

app = FastAPI(title="YukHub API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.CORS_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(posts.router)
app.include_router(meta.router)
app.include_router(saved_searches.router)
app.include_router(admin.router)

@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}
```

---

## 12. Migration Script

```sql
-- migrations/001_add_users_tenants_saved_searches.sql

CREATE TABLE IF NOT EXISTS tenants (
  id         SERIAL PRIMARY KEY,
  name       VARCHAR(128) NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
  id            SERIAL PRIMARY KEY,
  tenant_id     INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  username      VARCHAR(64) NOT NULL UNIQUE,
  password_hash VARCHAR(256) NOT NULL,
  is_active     BOOLEAN NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS saved_searches (
  id         SERIAL PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name       VARCHAR(128) NOT NULL,
  filters    JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_saved_searches_user ON saved_searches(user_id);

-- Indexes on cargo_posts
CREATE INDEX IF NOT EXISTS idx_cp_posted_at  ON cargo_posts(posted_at DESC) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_origin_reg ON cargo_posts(origin_region)  WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_dest_reg   ON cargo_posts(dest_region)    WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_cargo_type ON cargo_posts(cargo_type)     WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_truck_type ON cargo_posts(truck_type)     WHERE is_active = TRUE;

ALTER TABLE cargo_posts ADD COLUMN IF NOT EXISTS search_vector TSVECTOR
  GENERATED ALWAYS AS (
    to_tsvector('russian',
      COALESCE(original_text,'') || ' ' ||
      COALESCE(origin_raw,'')    || ' ' ||
      COALESCE(dest_raw,'')      || ' ' ||
      COALESCE(cargo_type,''))
  ) STORED;

CREATE INDEX IF NOT EXISTS idx_cp_search ON cargo_posts USING GIN(search_vector);

-- Seed: first tenant and admin user (change password immediately)
INSERT INTO tenants(name) VALUES ('YukHub Admin') ON CONFLICT DO NOTHING;
INSERT INTO users(tenant_id, username, password_hash)
VALUES (
  (SELECT id FROM tenants WHERE name = 'YukHub Admin'),
  'admin',
  -- bcrypt hash of 'changeme' — replace immediately
  '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj2NkMlxRsO6'
) ON CONFLICT DO NOTHING;
```

---

## 13. API Endpoint Summary

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/login` | None | Issue JWT cookie |
| POST | `/api/v1/auth/logout` | Cookie | Clear JWT cookie |
| GET | `/api/v1/posts` | Cookie | Paginated filtered list |
| GET | `/api/v1/posts/{id}` | Cookie | Single post detail |
| GET | `/api/v1/posts/stream` | Cookie | SSE stream of new posts |
| GET | `/api/v1/meta/regions` | Cookie | Distinct region values |
| GET | `/api/v1/meta/cargo-types` | Cookie | Distinct cargo types |
| GET | `/api/v1/meta/truck-types` | Cookie | Distinct truck types |
| GET | `/api/v1/saved-searches` | Cookie | User's saved searches |
| POST | `/api/v1/saved-searches` | Cookie | Create saved search |
| DELETE | `/api/v1/saved-searches/{id}` | Cookie | Delete saved search |
| POST | `/api/v1/admin/users` | Admin key | Create user |
| GET | `/api/v1/admin/users` | Admin key | List users |
| DELETE | `/api/v1/admin/users/{id}` | Admin key | Delete user |
| POST | `/api/v1/admin/tenants` | Admin key | Create tenant |
| GET | `/health` | None | Health check |
