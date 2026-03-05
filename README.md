# YukHub Backend Service

FastAPI-based REST API for the YukHub cargo logistics platform. Provides authenticated access to cargo posts collected from Telegram, real-time SSE streaming, saved searches, and admin user management.

---

## Tech Stack

| Component        | Technology                        |
|------------------|-----------------------------------|
| Framework        | FastAPI 0.115                     |
| ORM              | SQLAlchemy 2.0 (async)            |
| Database         | PostgreSQL 15                     |
| Auth             | JWT (python-jose) + bcrypt        |
| Config           | pydantic-settings                 |
| HTTP Server      | Uvicorn                           |
| Containerisation | Docker + Docker Compose           |

---

## Project Structure

```
yukhub-be-service/
├── api/
│   ├── app/
│   │   ├── main.py               # FastAPI app factory, middleware, lifespan
│   │   ├── config.py             # pydantic-settings (env vars)
│   │   ├── database.py           # SQLAlchemy async engine + session
│   │   ├── dependencies.py       # get_current_user, get_db
│   │   ├── notify_listener.py    # PostgreSQL LISTEN/NOTIFY for SSE
│   │   ├── models/
│   │   │   ├── cargo_post.py     # CargoPost ORM model (read-only)
│   │   │   ├── user.py           # Tenant, User, SavedSearch models
│   │   │   ├── tenant.py         # Re-exports
│   │   │   └── saved_search.py   # Re-exports
│   │   ├── schemas/
│   │   │   ├── auth.py           # LoginRequest, LoginResponse, CurrentUser
│   │   │   ├── posts.py          # CargoPostOut, PostsPage, PostsQuery
│   │   │   ├── saved_search.py   # SavedSearchCreate, SavedSearchOut
│   │   │   └── admin.py          # UserCreate, TenantCreate, etc.
│   │   ├── routers/
│   │   │   ├── auth.py           # /api/v1/auth/*
│   │   │   ├── posts.py          # /api/v1/posts/* + SSE stream
│   │   │   ├── meta.py           # /api/v1/meta/*
│   │   │   ├── saved_searches.py # /api/v1/saved-searches/*
│   │   │   └── admin.py          # /api/v1/admin/*
│   │   └── services/
│   │       ├── auth_service.py   # JWT issue/verify, password hashing
│   │       └── posts_service.py  # Query builder with filters/pagination
│   ├── migrations/
│   │   └── 001_add_users_tenants_saved_searches.sql
│   ├── tests/
│   │   ├── conftest.py           # Fixtures (SQLite in-memory)
│   │   ├── test_auth_service.py
│   │   ├── test_auth_router.py
│   │   ├── test_posts_router.py
│   │   ├── test_meta_router.py
│   │   ├── test_saved_searches_router.py
│   │   ├── test_admin_router.py
│   │   ├── test_health_and_sse.py
│   │   └── test_dependencies.py
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-test.txt
│   └── pyproject.toml
├── docker-compose.yml
├── .env.example
├── .gitignore
└── docs/
```

---

## Prerequisites

- **Python 3.12+**
- **PostgreSQL 15+** (or use Docker Compose)
- **Docker** and **Docker Compose** (for containerised deployment)

---

## Configuration

All configuration is via environment variables (twelve-factor app). Copy the example file:

```bash
cp .env.example .env
```

Edit `.env` with your values:

| Variable            | Description                              | Default / Example                                           |
|---------------------|------------------------------------------|-------------------------------------------------------------|
| `DATABASE_URL`      | PostgreSQL async DSN                     | `postgresql+asyncpg://yukhub:yukhub@localhost:5432/yukhub`  |
| `JWT_SECRET`        | HS256 signing secret (min 32 chars)      | *(must change)*                                             |
| `JWT_EXPIRE_HOURS`  | Token lifespan in hours                  | `8`                                                         |
| `POSTS_WINDOW_DAYS` | How many days back to show posts         | `15`                                                        |
| `CORS_ORIGIN`       | Allowed frontend origin                  | `http://localhost:5173`                                     |
| `ADMIN_KEY`         | Secret header value for admin endpoints  | *(must change)*                                             |
| `LOG_LEVEL`         | Log level (DEBUG, INFO, WARNING, ERROR)  | `INFO`                                                      |

---

## How to Build & Run

### Option A: Docker Compose (Recommended)

This starts PostgreSQL + the API service together.

```bash
# 1. Create .env from the example
cp .env.example .env
# Edit .env — at minimum change JWT_SECRET and ADMIN_KEY

# 2. Build and start
docker-compose up --build -d

# 3. Verify
curl http://localhost:8000/health
# → {"status":"ok","db":"ok"}
```

The migration SQL (`001_add_users_tenants_saved_searches.sql`) is automatically executed by the PostgreSQL container on first run (mounted into `/docker-entrypoint-initdb.d`).

### Option B: Local Development (without Docker)

```bash
# 1. Ensure PostgreSQL is running and create the database
createdb yukhub

# 2. Run the migration manually
psql -d yukhub -f api/migrations/001_add_users_tenants_saved_searches.sql

# 3. Create a virtual environment
cd api
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac

# 4. Install dependencies
pip install -r requirements.txt

# 5. Set environment variables (or create api/.env)
set DATABASE_URL=postgresql+asyncpg://yukhub:yukhub@localhost:5432/yukhub
set JWT_SECRET=my-super-secret-key-at-least-32-chars
set ADMIN_KEY=my-admin-key

# 6. Start the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## How to Stop

```bash
# Docker Compose
docker-compose down          # Stops containers (data preserved in volume)
docker-compose down -v       # Stops and removes volumes (deletes DB data)

# Local
# Press Ctrl+C in the terminal running uvicorn
```

---

## How to Run Tests

Tests use an in-memory SQLite database — no PostgreSQL required.

```bash
cd api

# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_posts_router.py -v

# Run with coverage (optional — install pytest-cov first)
python -m pytest tests/ --cov=app --cov-report=term-missing
```

**Current test results: 52 tests, all passing.**

---

## API Reference

All endpoints except `/health` and `/api/v1/auth/login` require a valid JWT cookie (`yukhub_token`).

### Health Check

| Method | Path      | Auth | Description    |
|--------|-----------|------|----------------|
| GET    | `/health` | None | Health check   |

**Response:**
```json
{"status": "ok", "db": "ok"}
```

---

### Authentication

| Method | Path                    | Auth   | Description         |
|--------|-------------------------|--------|---------------------|
| POST   | `/api/v1/auth/login`    | None   | Issue JWT cookie    |
| POST   | `/api/v1/auth/logout`   | Cookie | Clear JWT cookie    |

**Login Request:**
```json
POST /api/v1/auth/login
{
  "username": "admin",
  "password": "changeme"
}
```

**Login Response (200):**
```json
{
  "username": "admin",
  "tenant_name": "YukHub Admin"
}
```
Cookie `yukhub_token` is set as `HttpOnly; Secure; SameSite=Strict`.

---

### Cargo Posts

| Method | Path                       | Auth   | Description                     |
|--------|----------------------------|--------|---------------------------------|
| GET    | `/api/v1/posts`            | Cookie | Paginated filtered list         |
| GET    | `/api/v1/posts/{id}`       | Cookie | Single post detail              |
| GET    | `/api/v1/posts/stream`     | Cookie | SSE stream of new posts         |

**List Posts — Query Parameters:**

| Parameter       | Type    | Description                                    |
|-----------------|---------|------------------------------------------------|
| `search`        | string  | Full-text search (PostgreSQL tsquery)           |
| `origin_region` | string  | Comma-separated origin regions                  |
| `dest_region`   | string  | Comma-separated destination regions             |
| `cargo_type`    | string  | Comma-separated cargo types                     |
| `truck_type`    | string  | Comma-separated truck types                     |
| `date_from`     | string  | YYYY-MM-DD                                      |
| `date_to`       | string  | YYYY-MM-DD                                      |
| `weight_min`    | number  | Minimum cargo weight (kg)                       |
| `weight_max`    | number  | Maximum cargo weight (kg)                       |
| `price_min`     | number  | Minimum price (USD)                             |
| `price_max`     | number  | Maximum price (USD)                             |
| `has_phone`     | boolean | Only posts with contact phone                   |
| `sort`          | enum    | `posted_at_desc` (default), `posted_at_asc`, `price_asc`, `price_desc`, `weight_desc` |
| `page`          | int     | Page number (≥ 1, default 1)                    |
| `page_size`     | int     | Items per page (10–100, default 30)             |

**Example:**
```
GET /api/v1/posts?origin_region=Tashkent&cargo_type=Cotton&sort=price_desc&page=1&page_size=20
```

**Response (200):**
```json
{
  "items": [
    {
      "id": 1,
      "tg_message_id": 12345,
      "tg_group_name": "logistics_uz",
      "original_text": "Тошкент → Самарканд пахта 20 тонна...",
      "posted_at": "2026-03-01T10:30:00Z",
      "origin_region": "Tashkent",
      "dest_region": "Samarkand",
      "cargo_type": "Cotton",
      "cargo_weight_kg": 20000.0,
      "price_usd": 3500.0,
      "contact_phone": "+998901234567",
      "parse_confidence": 0.95,
      ...
    }
  ],
  "total": 142,
  "page": 1,
  "page_size": 20,
  "has_next": true
}
```

**SSE Stream:**
```
GET /api/v1/posts/stream

event: new_post
data: {"id":123,"origin_region":"Tashkent","dest_region":"Samarkand",...}

: ping
```

---

### Filter Metadata

| Method | Path                          | Auth   | Description            |
|--------|-------------------------------|--------|------------------------|
| GET    | `/api/v1/meta/regions`        | Cookie | Distinct regions       |
| GET    | `/api/v1/meta/cargo-types`    | Cookie | Distinct cargo types   |
| GET    | `/api/v1/meta/truck-types`    | Cookie | Distinct truck types   |

Responses are cached for 10 minutes.

**Regions Response:**
```json
{
  "origin_regions": ["Andijan", "Bukhara", "Tashkent", ...],
  "dest_regions": ["Fergana", "Samarkand", ...]
}
```

---

### Saved Searches

| Method | Path                               | Auth   | Description            |
|--------|------------------------------------|--------|------------------------|
| GET    | `/api/v1/saved-searches`           | Cookie | List user's searches   |
| POST   | `/api/v1/saved-searches`           | Cookie | Create (max 20/user)   |
| DELETE | `/api/v1/saved-searches/{id}`      | Cookie | Delete (own only)      |

**Create Request:**
```json
POST /api/v1/saved-searches
{
  "name": "Tashkent Cotton",
  "filters": {
    "origin_region": "Tashkent",
    "cargo_type": "Cotton"
  }
}
```

---

### Admin Endpoints

Require `X-Admin-Key` header matching the `ADMIN_KEY` environment variable.

| Method | Path                          | Auth       | Description      |
|--------|-------------------------------|------------|------------------|
| POST   | `/api/v1/admin/tenants`       | Admin key  | Create tenant    |
| POST   | `/api/v1/admin/users`         | Admin key  | Create user      |
| GET    | `/api/v1/admin/users`         | Admin key  | List all users   |
| DELETE | `/api/v1/admin/users/{id}`    | Admin key  | Delete user      |

**Create Tenant:**
```json
POST /api/v1/admin/tenants
X-Admin-Key: your-admin-key
{
  "name": "OctoBank"
}
```

**Create User:**
```json
POST /api/v1/admin/users
X-Admin-Key: your-admin-key
{
  "username": "john",
  "password": "secretpass123",
  "tenant_id": 1
}
```

---

## OpenAPI Documentation

When the server is running, interactive API docs are available at:

- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## Default Seed Data

The migration creates:
- **Tenant:** "YukHub Admin" (id=1)
- **User:** `admin` / `changeme` (change password immediately via the admin API)

---

## Architecture Notes

- **Stateless API** — can be horizontally scaled behind a load balancer
- **SSE fan-out** — a single PostgreSQL `LISTEN` connection fans out notifications to all connected browser tabs via in-memory queues
- **JWT cookies** — `HttpOnly`, `Secure`, `SameSite=Strict` for XSS protection
- **Structured JSON logs** — every request logged with trace ID, method, path, status, duration
- The Telegram collector service writes to `cargo_posts`; the API reads from it (read-only relationship)
