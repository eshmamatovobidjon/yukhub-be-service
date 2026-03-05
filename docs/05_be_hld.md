# YukHub — Backend High Level Design (HLD)

## 1. Technology Stack

| Component | Choice | Rationale |
|---|---|---|
| Framework | FastAPI | Already used in existing collector; async native, auto OpenAPI docs |
| ORM | SQLAlchemy 2.0 (async) | Mature, type-safe, parameterised queries |
| Database | PostgreSQL 15 | Already in use; strong full-text search support |
| Auth | python-jose (JWT) + passlib (bcrypt) | Standard, well-maintained |
| Config | pydantic-settings | Env-var management with validation |
| HTTP server | Uvicorn + Gunicorn | Production-grade ASGI serving |
| Containerisation | Docker + Docker Compose | Consistent with existing stack |

---

## 2. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Internet                                 │
└───────────────────────────┬─────────────────────────────────────┘
                            │ HTTPS
┌───────────────────────────▼─────────────────────────────────────┐
│                    Nginx (reverse proxy)                         │
│              TLS termination / static files                      │
└──────────────┬────────────────────────────────────┬─────────────┘
               │                                    │
  /api/*  ─────▼────────────────────────       /* ──▼──────────────
┌──────────────────────────────────────┐    ┌──────────────────────┐
│         YukHub API Service           │    │   React SPA (built   │
│   (FastAPI + Uvicorn, port 8000)     │    │    static files)     │
│                                      │    └──────────────────────┘
│  ┌─────────────┐  ┌───────────────┐  │
│  │  Auth       │  │  Posts        │  │
│  │  Router     │  │  Router       │  │
│  │             │  │  + SSE stream │  │
│  └─────────────┘  └───────────────┘  │
│  ┌─────────────┐  ┌───────────────┐  │
│  │  Saved      │  │  Meta         │  │
│  │  Searches   │  │  Router       │  │
│  │  Router     │  └───────────────┘  │
│  └─────────────┘                     │
│  ┌─────────────┐                     │
│  │  Admin      │                     │
│  │  Router     │                     │
│  └─────────────┘                     │
│                                      │
│  ┌─────────────────────────────────┐ │
│  │     SQLAlchemy Async Session    │ │
│  └────────────────┬────────────────┘ │
└───────────────────│──────────────────┘
                    │
┌───────────────────▼──────────────────┐
│          PostgreSQL 15               │
│                                      │
│  cargo_posts   users   tenants       │
│  saved_searches                      │
└──────────────────────────────────────┘
         ▲
         │ writes
┌────────┴─────────────────────────────┐
│     Telegram Collector Service       │
│     (Telethon + LLM enrichment)      │
└──────────────────────────────────────┘
```

---

## 3. Database Schema

### Existing table (unchanged)
```sql
-- Already exists — DO NOT alter
cargo_posts (
  id                SERIAL PRIMARY KEY,
  tg_message_id     BIGINT,
  tg_group_name     VARCHAR(128),
  tg_sender_id      BIGINT,
  tg_sender_name    VARCHAR(256),
  original_text     TEXT,
  posted_at         TIMESTAMPTZ,
  origin_raw        VARCHAR(256),
  origin_region     VARCHAR(128),
  dest_raw          VARCHAR(256),
  dest_region       VARCHAR(128),
  dest_country      VARCHAR(128),
  cargo_type        VARCHAR(128),
  cargo_weight_kg   NUMERIC(10,2),
  cargo_volume_m3   NUMERIC(10,2),
  truck_type        VARCHAR(64),
  truck_tonnage     NUMERIC(6,2),
  pickup_date       TIMESTAMPTZ,
  delivery_date     TIMESTAMPTZ,
  contact_phone     VARCHAR(32),
  contact_name      VARCHAR(256),
  price_raw         TEXT,
  price_usd         NUMERIC(10,2),
  parse_confidence  NUMERIC(3,2),
  parsed_fields     JSONB,
  parse_error       TEXT,
  collected_at      TIMESTAMPTZ,
  is_active         BOOLEAN
)
```

### New tables (migrations)

```sql
-- Tenants (client companies)
CREATE TABLE tenants (
  id          SERIAL PRIMARY KEY,
  name        VARCHAR(128) NOT NULL UNIQUE,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Users
CREATE TABLE users (
  id           SERIAL PRIMARY KEY,
  tenant_id    INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  username     VARCHAR(64) NOT NULL UNIQUE,
  password_hash VARCHAR(256) NOT NULL,    -- bcrypt
  is_active    BOOLEAN NOT NULL DEFAULT TRUE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Saved searches
CREATE TABLE saved_searches (
  id         SERIAL PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name       VARCHAR(128) NOT NULL,
  filters    JSONB NOT NULL,              -- FilterState snapshot
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_saved_searches_user ON saved_searches(user_id);
```

### Required indexes on cargo_posts (add via migration)

```sql
CREATE INDEX IF NOT EXISTS idx_cp_posted_at   ON cargo_posts(posted_at DESC) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_origin_reg  ON cargo_posts(origin_region) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_dest_reg    ON cargo_posts(dest_region)   WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_cargo_type  ON cargo_posts(cargo_type)    WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_cp_truck_type  ON cargo_posts(truck_type)    WHERE is_active = TRUE;

-- Full-text search index
ALTER TABLE cargo_posts ADD COLUMN IF NOT EXISTS search_vector TSVECTOR
  GENERATED ALWAYS AS (
    to_tsvector('russian', COALESCE(original_text, '') || ' ' ||
                           COALESCE(origin_raw, '') || ' ' ||
                           COALESCE(dest_raw, '') || ' ' ||
                           COALESCE(cargo_type, ''))
  ) STORED;

CREATE INDEX IF NOT EXISTS idx_cp_search ON cargo_posts USING GIN(search_vector);
```

---

## 4. Service Components

### 4.1 Auth Flow

```
POST /api/v1/auth/login
  ↓
Validate username + password against users table (bcrypt verify)
  ↓
Issue JWT: { sub: username, tenant_id, tenant_name, exp: now+8h }
Sign with HS256 using JWT_SECRET env var
  ↓
Set-Cookie: yukhub_token=<jwt>; HttpOnly; Secure; SameSite=Strict; Path=/
  ↓
Return 200 { username, tenant_name }
```

### 4.2 Request Authentication Middleware

Every protected endpoint goes through a FastAPI dependency `get_current_user`:

```
Incoming request
  ↓
Read cookie 'yukhub_token'
  ↓
Decode + verify JWT (signature, expiry)
  ↓
If invalid → 401 Unauthorized (clears cookie)
  ↓
Inject CurrentUser into route handler
```

### 4.3 Posts Query Pipeline

```
GET /api/v1/posts?origin_region=Tashkent&cargo_type=chips&page=2
  ↓
Parse + validate query params (Pydantic PostsQuery model)
  ↓
Build SQLAlchemy SELECT on cargo_posts
  WHERE is_active = TRUE
  AND posted_at >= NOW() - INTERVAL 'N days'   -- POSTS_WINDOW_DAYS
  AND origin_region = ANY([:regions])           -- if filter set
  AND to_tsquery matches search_vector          -- if search set
  ...
  ↓
COUNT query (same WHERE, no LIMIT/OFFSET) → total
  ↓
Data query with ORDER BY + LIMIT + OFFSET → items
  ↓
Serialise to PostsPage response model
  ↓
Return JSON
```

### 4.4 SSE Real-Time Flow

```
Collector enriches new post → sets is_active=TRUE
       │
       ├─ UPDATE cargo_posts SET parsed_fields=..., is_active=TRUE WHERE id=N
       │
       └─ SELECT pg_notify('new_cargo_post', row_to_json(row)::text)
                                    │
                           PostgreSQL NOTIFY
                                    │
              ┌─────────────────────▼────────────────────────┐
              │   asyncpg listener pool in API service        │
              │   (one shared connection for all listeners)   │
              └─────────────────────┬────────────────────────┘
                                    │ notification received
                          iterate connected SSE clients
                                    │
              ┌─────────────────────▼────────────────────────┐
              │   StreamingResponse (one per browser tab)     │
              │   push:  event: new_post                      │
              │          data: {id, origin_region, ...}       │
              └──────────────────────────────────────────────┘
```

Key design choices:
- A **single asyncpg listener connection** is shared across all SSE clients (not one listener per client). The notification is received once and fanned out in Python.
- SSE clients are tracked in a module-level `asyncio.Queue` per connection, stored in a set `_sse_clients: set[asyncio.Queue]`.
- When the API receives a NOTIFY, it puts the payload into every client queue. Each SSE response generator reads from its queue and yields events.
- On client disconnect (browser closes tab), the generator's `finally` block removes the queue from `_sse_clients`.

All users share one `cargo_posts` data pool. Tenants are isolated only at the user level:

- `users.tenant_id` links to `tenants.id`
- `saved_searches.user_id` links to `users.id`
- No row-level security on `cargo_posts` — all authenticated users can query all posts
- The JWT carries `tenant_id` and `tenant_name` for display purposes (e.g. "Logged in as: OctoBank")
- To onboard a new client: `INSERT INTO tenants(name) ...` + `INSERT INTO users(tenant_id, username, password_hash) ...`

---

## 6. Configuration (Environment Variables)

| Variable | Description | Example |
|---|---|---|
| `DATABASE_URL` | PostgreSQL DSN | `postgresql+asyncpg://yukhub:pass@postgres:5432/yukhub` |
| `JWT_SECRET` | HS256 signing secret (min 32 chars) | `supersecretkeyhere` |
| `JWT_EXPIRE_HOURS` | Token lifespan in hours | `8` |
| `POSTS_WINDOW_DAYS` | How many days back to show posts | `15` |
| `CORS_ORIGIN` | Allowed frontend origin | `https://app.yukhub.uz` |
| `ADMIN_KEY` | Secret for admin endpoints | `adminkey123` |
| `LOG_LEVEL` | Log level | `INFO` |

---

## 7. Docker Compose Integration

The API service is added to the existing `docker-compose.yml` as a new service:

```yaml
api:
  build: ./api
  env_file: .env
  ports:
    - "8000:8000"
  depends_on:
    - postgres
  restart: unless-stopped
```

The existing `postgres` and `collector` services are unchanged.
