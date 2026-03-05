-- =============================================================================
-- YukHub – Migration 001
-- Creates tenants, users, saved_searches tables and indexes on cargo_posts.
-- =============================================================================

-- ---- Tenants ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tenants (
    id         SERIAL PRIMARY KEY,
    name       VARCHAR(128) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---- Users ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    tenant_id     INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    username      VARCHAR(64) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---- Saved Searches ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS saved_searches (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       VARCHAR(128) NOT NULL,
    filters    JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_saved_searches_user ON saved_searches(user_id);

-- ---- Seed: default tenant + admin user --------------------------------------
-- Password is bcrypt hash of 'changeme' — CHANGE IMMEDIATELY after first login
INSERT INTO tenants(name) VALUES ('YukHub Admin') ON CONFLICT DO NOTHING;

INSERT INTO users(tenant_id, username, password_hash, created_at)
VALUES (
    (SELECT id FROM tenants WHERE name = 'YukHub Admin'),
    'admin',
    '$2b$12$xkq7MD6yLhejUTZoOQdyYenrTkVI3JzJ7a5es8VNj1rT//cHmDiSS',
    NOW()
) ON CONFLICT DO NOTHING;

-- ---- Partial indexes on cargo_posts (for active posts only) -----------------
-- These run after seed so that a missing cargo_posts table does not abort the
-- seed inserts.  The collector creates cargo_posts on first start.
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'cargo_posts') THEN
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_cp_posted_at  ON cargo_posts(posted_at DESC) WHERE is_active = TRUE';
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_cp_origin_reg ON cargo_posts(origin_region)  WHERE is_active = TRUE';
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_cp_dest_reg   ON cargo_posts(dest_region)    WHERE is_active = TRUE';
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_cp_cargo_type ON cargo_posts(cargo_type)     WHERE is_active = TRUE';
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_cp_truck_type ON cargo_posts(truck_type)     WHERE is_active = TRUE';
  END IF;
END $$;

-- ---- Full-text search generated column + GIN index --------------------------
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'cargo_posts') THEN
    EXECUTE 'ALTER TABLE cargo_posts ADD COLUMN IF NOT EXISTS search_vector TSVECTOR
        GENERATED ALWAYS AS (
            to_tsvector(''russian'',
                COALESCE(original_text, '''') || '' '' ||
                COALESCE(origin_raw, '''')    || '' '' ||
                COALESCE(dest_raw, '''')      || '' '' ||
                COALESCE(cargo_type, ''''))
        ) STORED';
    EXECUTE 'CREATE INDEX IF NOT EXISTS idx_cp_search ON cargo_posts USING GIN(search_vector)';
  END IF;
END $$;

-- ---- pg_notify trigger for real-time SSE ------------------------------------
-- Fires on INSERT/UPDATE of active cargo_posts, sending the row as JSON to
-- the 'new_cargo_post' channel so the API can push SSE events to the UI.
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'cargo_posts') THEN
    EXECUTE $fn$
      CREATE OR REPLACE FUNCTION notify_new_cargo_post() RETURNS trigger AS $t$
      BEGIN
          PERFORM pg_notify(
              'new_cargo_post',
              json_build_object(
                  'id', NEW.id,
                  'tg_message_id', NEW.tg_message_id,
                  'tg_group_name', NEW.tg_group_name,
                  'original_text', NEW.original_text,
                  'posted_at', NEW.posted_at,
                  'origin_raw', NEW.origin_raw,
                  'origin_region', NEW.origin_region,
                  'dest_raw', NEW.dest_raw,
                  'dest_region', NEW.dest_region,
                  'dest_country', NEW.dest_country,
                  'cargo_type', NEW.cargo_type,
                  'cargo_weight_kg', NEW.cargo_weight_kg,
                  'cargo_volume_m3', NEW.cargo_volume_m3,
                  'truck_type', NEW.truck_type,
                  'truck_tonnage', NEW.truck_tonnage,
                  'pickup_date', NEW.pickup_date,
                  'contact_phone', NEW.contact_phone,
                  'contact_name', NEW.contact_name,
                  'price_raw', NEW.price_raw,
                  'price_usd', NEW.price_usd,
                  'parse_confidence', NEW.parse_confidence
              )::text
          );
          RETURN NEW;
      END;
      $t$ LANGUAGE plpgsql
    $fn$;

    EXECUTE $trg$
      CREATE TRIGGER trg_new_cargo_post
          AFTER INSERT OR UPDATE ON cargo_posts
          FOR EACH ROW
          WHEN (NEW.is_active = TRUE)
          EXECUTE FUNCTION notify_new_cargo_post()
    $trg$;
  END IF;
END $$;
