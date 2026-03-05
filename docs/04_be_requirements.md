# YukHub — Backend Requirements

## 1. Functional Requirements

### FR-BE-01 Authentication
- The backend must issue a JWT token when valid username + password credentials are provided.
- The JWT must be returned as an `httpOnly`, `Secure`, `SameSite=Strict` cookie named `yukhub_token`.
- The JWT payload must include: `sub` (username), `tenant_id`, `tenant_name`, `exp` (expiry).
- Token lifespan: 8 hours. No refresh token for v1.
- A logout endpoint must clear the cookie.
- Passwords must be stored as bcrypt hashes (cost factor ≥ 12).
- Failed login attempts do not reveal whether the username exists or the password is wrong ("Invalid credentials").

### FR-BE-02 Cargo Posts — List
- `GET /api/v1/posts` returns a paginated list of cargo posts where `is_active = true`.
- Default time window: posts with `posted_at` within the last 15 days. This value must be configurable via an environment variable (`POSTS_WINDOW_DAYS`).
- Supported filter query parameters:
  | Parameter | Type | Description |
  |---|---|---|
  | `search` | string | Full-text search across `original_text`, `origin_raw`, `dest_raw`, `cargo_type` |
  | `origin_region` | comma-separated strings | Filter by one or more origin regions |
  | `dest_region` | comma-separated strings | Filter by one or more destination regions |
  | `cargo_type` | comma-separated strings | Filter by cargo type |
  | `truck_type` | comma-separated strings | Filter by truck type |
  | `date_from` | YYYY-MM-DD | Filter posts with `posted_at ≥ date_from` |
  | `date_to` | YYYY-MM-DD | Filter posts with `posted_at ≤ date_to` |
  | `weight_min` | number | Filter `cargo_weight_kg ≥ weight_min` |
  | `weight_max` | number | Filter `cargo_weight_kg ≤ weight_max` |
  | `price_min` | number | Filter `price_usd ≥ price_min` |
  | `price_max` | number | Filter `price_usd ≤ price_max` |
  | `has_phone` | boolean | If true, only return posts where `contact_phone IS NOT NULL` |
  | `sort` | enum | `posted_at_desc` (default), `posted_at_asc`, `price_asc`, `price_desc`, `weight_desc` |
  | `page` | integer (≥1) | Page number, default 1 |
  | `page_size` | integer (10–100) | Items per page, default 30 |
- Response must include `total` (count of matching posts), `items`, `page`, `page_size`, `has_next`.

### FR-BE-03 Cargo Posts — Single
- `GET /api/v1/posts/{id}` returns the full detail of one post.
- Returns 404 if not found or `is_active = false`.

### FR-BE-04 Filter Metadata — Enumerations
- `GET /api/v1/meta/regions` returns the list of distinct `origin_region` and `dest_region` values present in the database (for populating filter dropdowns dynamically).
- `GET /api/v1/meta/cargo-types` returns distinct active `cargo_type` values.
- `GET /api/v1/meta/truck-types` returns distinct active `truck_type` values.
- These endpoints are cached for 10 minutes.

### FR-BE-05 Saved Searches
- `GET /api/v1/saved-searches` returns all saved searches for the authenticated user.
- `POST /api/v1/saved-searches` creates a new saved search with a name and filter snapshot. Maximum 20 per user; returns 422 if exceeded.
- `DELETE /api/v1/saved-searches/{id}` deletes a saved search belonging to the authenticated user. Returns 403 if the search belongs to another user.

### FR-BE-06 User Management (Admin Only)
- `POST /api/v1/admin/users` creates a new user. Requires `X-Admin-Key` header matching a secret configured via environment variable.
- `GET /api/v1/admin/users` lists all users. Same auth requirement.
- `DELETE /api/v1/admin/users/{id}` deletes a user.
- `POST /api/v1/admin/tenants` creates a new tenant (client company).
- These endpoints are intentionally minimal — full admin UI is out of scope for v1.

### FR-BE-07 Telegram Collector (Existing Service)
- The existing collector service (Telethon + asyncio) continues to operate as a background process.
- It writes to `cargo_posts` table. The API service reads from the same database (read-only for the API layer).
- No API changes are required to the collector itself.

### FR-BE-09 Real-Time Post Streaming (SSE)
- `GET /api/v1/posts/stream` is a persistent SSE endpoint requiring a valid JWT cookie.
- On connect, the server begins listening on the PostgreSQL notification channel `new_cargo_post`.
- When a new enriched post is inserted by the collector and a `NOTIFY` is fired, the server pushes an SSE event to all connected clients:
  ```
  event: new_post
  data: {"id":123,"origin_region":"Tashkent","dest_region":"Samarkand",...}
  ```
  The payload is the full `CargoPostOut` JSON for the new post.
- The endpoint sends a keep-alive comment (`: ping`) every 25 seconds to prevent proxy timeouts.
- The server must support many simultaneous SSE connections (one per logged-in browser tab). Each connection holds one asyncpg listener — connections are cleaned up immediately on client disconnect.
- The collector must execute `SELECT pg_notify('new_cargo_post', row_to_json(row)::text)` after inserting and enriching each new active post.

### FR-BE-10 Collector NOTIFY Integration
- After the enrichment worker successfully sets `is_active = true` and writes `parsed_fields` for a post, it must call `pg_notify('new_cargo_post', <json>)` within the same transaction.
- The notification payload is a JSON object containing all fields of `CargoPostOut`.
- Posts marked `is_active = false` (non-cargo) must NOT trigger a notification.
- `GET /health` returns `{ "status": "ok", "db": "ok" }` without authentication. Used by load balancers and monitoring.

---

## 2. Non-Functional Requirements

### NFR-BE-01 Performance
- `GET /api/v1/posts` must respond within 300 ms at p95 for a filtered query against up to 500 000 rows.
- Required database indexes: `posted_at DESC`, `origin_region`, `dest_region`, `cargo_type`, `truck_type`, `is_active`.
- Full-text search uses PostgreSQL `to_tsvector` / `to_tsquery` with a GIN index on `original_text`.

### NFR-BE-02 Security
- All endpoints except `/health` and `/api/v1/auth/login` require a valid JWT cookie.
- CORS: allow requests only from the configured frontend origin (`CORS_ORIGIN` env var).
- Rate limiting: max 120 requests per minute per IP on auth endpoints; 300 per minute on list endpoints.
- No raw SQL strings accepted from client input — all queries use SQLAlchemy ORM or parameterised queries.

### NFR-BE-03 Scalability
- The API service is stateless. It can be horizontally scaled behind a load balancer.
- The JWT secret must be stored in an environment variable (not hardcoded) so all instances share it.

### NFR-BE-04 Reliability
- The API service must start independently of the collector. A collector crash must not affect the API.
- Database connection pool: min 5, max 20 connections.
- All unhandled exceptions must be caught, logged with a trace ID, and return a generic 500 response (no stack traces exposed to clients).

### NFR-BE-05 Observability
- Structured JSON logs for every request: method, path, status, duration_ms, user.
- Errors logged at ERROR level with full traceback.
- `/metrics` endpoint (Prometheus format) exposing request count, latency histograms, DB pool usage (optional for v1, recommended for v2).

### NFR-BE-06 Deployability
- The API service is packaged as a Docker container.
- Configuration is 100% via environment variables (twelve-factor app).
- Runs on the same Docker Compose stack as the existing collector and PostgreSQL.
