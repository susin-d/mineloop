-- =============================================================================
-- MineLoop CRM — 002: hub event outbox store and device registry (D-26, D-36, D-37)
-- Applied by Alembic revision 0003_edge_events after 001_initial_schema.sql.
-- Contract: crm/iot/contract/hub_events.schema.json
-- =============================================================================

-- Read-only registry fields on each site hub, filled from its `hub.status` events.
ALTER TABLE edge_devices
    ADD COLUMN IF NOT EXISTS agent_version TEXT,
    ADD COLUMN IF NOT EXISTS status_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS status_at TIMESTAMPTZ;

-- One stream per hub outbox file. A wiped SD card starts a new stream, so `seq`
-- can restart at 1 without clashing with what the CRM already holds.
CREATE TABLE IF NOT EXISTS edge_streams (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    edge_device_id UUID NOT NULL REFERENCES edge_devices(id) ON DELETE CASCADE,
    stream_id UUID NOT NULL,
    acked_seq INTEGER NOT NULL DEFAULT 0 CHECK (acked_seq >= 0),
    max_seq INTEGER NOT NULL DEFAULT 0 CHECK (max_seq >= acked_seq),
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_event_at TIMESTAMPTZ,
    UNIQUE (edge_device_id, stream_id)
);

-- Every event exactly as the hub sent it. Never updated except for the
-- projection bookkeeping columns; never deleted.
CREATE TABLE IF NOT EXISTS hub_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID NOT NULL UNIQUE,
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    edge_device_id UUID NOT NULL REFERENCES edge_devices(id) ON DELETE RESTRICT,
    stream_pk UUID NOT NULL REFERENCES edge_streams(id) ON DELETE RESTRICT,
    seq INTEGER NOT NULL CHECK (seq >= 1),
    event_type TEXT NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    clock_synced BOOLEAN NOT NULL,
    uptime_s INTEGER NOT NULL CHECK (uptime_s >= 0),
    batch_code TEXT,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    projection TEXT NOT NULL DEFAULT 'applied' CHECK (
        projection IN ('applied', 'stored', 'quarantined')
    ),
    projection_error TEXT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (stream_pk, seq)
);

CREATE INDEX IF NOT EXISTS idx_hub_events_site_time ON hub_events (site_id, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_hub_events_batch_type ON hub_events (batch_code, event_type)
    WHERE batch_code IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_hub_events_device_time ON hub_events (edge_device_id, received_at DESC);

-- The event payload is evidence: block edits to what the hub sent.
CREATE OR REPLACE FUNCTION prevent_hub_event_rewrite()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'hub_events are append-only (D-26)';
    END IF;
    IF NEW.event_id IS DISTINCT FROM OLD.event_id
        OR NEW.seq IS DISTINCT FROM OLD.seq
        OR NEW.event_type IS DISTINCT FROM OLD.event_type
        OR NEW.event_time IS DISTINCT FROM OLD.event_time
        OR NEW.data IS DISTINCT FROM OLD.data
        OR NEW.batch_code IS DISTINCT FROM OLD.batch_code THEN
        RAISE EXCEPTION 'hub_events payload is immutable (D-26)';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_hub_events_immutable ON hub_events;
CREATE TRIGGER trg_hub_events_immutable
    BEFORE UPDATE OR DELETE ON hub_events
    FOR EACH ROW EXECUTE FUNCTION prevent_hub_event_rewrite();

-- SMS jobs gain a lease so a job claimed by a hub that then lost power is
-- offered again (at-least-once; the hub remembers job IDs it already sent).
ALTER TABLE sms_outbox
    ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0);
