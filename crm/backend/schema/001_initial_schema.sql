-- =============================================================================
-- MineLoop Custom CRM — Canonical PostgreSQL Schema (v1)
-- Target: Lakebase Postgres on Neon (aws-ap-southeast-1) / PostgreSQL 16+
-- Decisions: D-08, D-09, D-10, D-11, D-16, D-17, D-18, D-22, D-23, D-24, D-25
--
-- Safety Invariants Enforced at Database Layer:
--   1. Quality Release Gate (trg_blocks_release_gate):
--      - Only legal state transitions are permitted.
--      - PendingTest -> Released requires a Pass row in quality_tests AND a non-null product_class.
--      - Held lots are permanently terminal and cannot be edited back to Released.
--   2. Released-Only Dispatch (trg_order_blocks_released_only):
--      - order_blocks rejects any lot whose status != 'Released' or site_id mismatches.
--      - UNIQUE(block_id) prevents double-dispatching a lot.
--   3. Tamper-Evident Audit Chain (trg_stage_records_immutable):
--      - stage_records is strictly append-only (UPDATE and DELETE raise exceptions).
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -----------------------------------------------------------------------------
-- 1. Multi-Site Tenancy, RBAC & Edge Devices
-- -----------------------------------------------------------------------------

CREATE TABLE sites (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_code TEXT NOT NULL UNIQUE CHECK (site_code ~ '^[A-Z0-9]{2,12}$'),
    name TEXT NOT NULL,
    district TEXT NOT NULL,
    state TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    auth_user_id TEXT UNIQUE,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT,
    is_org_admin BOOLEAN NOT NULL DEFAULT FALSE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE site_memberships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN (
        'OrgAdmin',
        'PlantOperator',
        'QALabVerifier',
        'DispatchManager'
    )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (site_id, user_id)
);

CREATE INDEX idx_site_memberships_user ON site_memberships (user_id);
CREATE INDEX idx_site_memberships_site ON site_memberships (site_id);

CREATE TABLE edge_devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
    device_name TEXT NOT NULL,
    api_key_hash TEXT NOT NULL UNIQUE,
    last_seen_at TIMESTAMPTZ,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_edge_devices_site ON edge_devices (site_id);

-- -----------------------------------------------------------------------------
-- 2. Product Lines & CO2 Emission Factors (Scale-Agnostic, Proof-Linked)
-- -----------------------------------------------------------------------------

CREATE TABLE product_lines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
    code TEXT NOT NULL CHECK (code IN ('C', 'G')),
    binder_type TEXT NOT NULL CHECK (binder_type IN ('cement', 'geopolymer')),
    name TEXT NOT NULL,
    trial_proof_ref TEXT,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (site_id, code)
);

CREATE INDEX idx_product_lines_site ON product_lines (site_id);

CREATE TABLE co2_emission_factors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_line_id UUID NOT NULL REFERENCES product_lines(id) ON DELETE CASCADE,
    kg_co2_per_block NUMERIC(10, 4) NOT NULL CHECK (kg_co2_per_block >= 0),
    verification_status TEXT NOT NULL DEFAULT 'Provisional' CHECK (
        verification_status IN ('Provisional', 'Verified')
    ),
    proof_ref TEXT,
    source_citation TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL DEFAULT now(),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_co2_factors_line_active
    ON co2_emission_factors (product_line_id, effective_from DESC)
    WHERE active = TRUE;

-- -----------------------------------------------------------------------------
-- 3. Pit-Sludge Batches & Edge Water Telemetry
-- -----------------------------------------------------------------------------

CREATE TABLE batches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    batch_code TEXT NOT NULL UNIQUE,
    intake_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    flocculation_log JSONB NOT NULL DEFAULT '{}'::jsonb,
    dewatering_status TEXT NOT NULL DEFAULT 'Intake' CHECK (
        dewatering_status IN ('Intake', 'Dewatering', 'CakeReady', 'Completed', 'Faulted')
    ),
    cake_ready_at TIMESTAMPTZ,
    operator_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    evidence_photo_key TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_batches_site_intake ON batches (site_id, intake_at DESC);

CREATE TABLE water_telemetry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    batch_id UUID REFERENCES batches(id) ON DELETE SET NULL,
    edge_device_id UUID REFERENCES edge_devices(id) ON DELETE SET NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    recorded_at TIMESTAMPTZ NOT NULL,
    grade_a_litres NUMERIC(12, 3) NOT NULL DEFAULT 0 CHECK (grade_a_litres >= 0),
    grade_b_litres NUMERIC(12, 3) NOT NULL DEFAULT 0 CHECK (grade_b_litres >= 0),
    grade_c_litres NUMERIC(12, 3) NOT NULL DEFAULT 0 CHECK (grade_c_litres >= 0),
    turbidity_health TEXT NOT NULL DEFAULT 'OK' CHECK (
        turbidity_health IN ('OK', 'Degraded', 'Fault')
    ),
    failsafe_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    fault_codes TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    raw_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_water_telemetry_batch_time ON water_telemetry (batch_id, recorded_at DESC);
CREATE INDEX idx_water_telemetry_site_time ON water_telemetry (site_id, recorded_at DESC);

-- -----------------------------------------------------------------------------
-- 4. Blocks (Lots), Quality Tests & Append-Only Stage Records
-- -----------------------------------------------------------------------------

CREATE TABLE blocks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    lot_code TEXT NOT NULL UNIQUE,
    batch_id UUID NOT NULL REFERENCES batches(id) ON DELETE RESTRICT,
    product_line_id UUID NOT NULL REFERENCES product_lines(id) ON DELETE RESTRICT,
    product_class TEXT CHECK (
        product_class IS NULL OR product_class IN (
            'Landscaping',
            'Masonry_IS2185',
            'Paver_IS15658'
        )
    ),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    press_force_kn NUMERIC(10, 2) CHECK (press_force_kn IS NULL OR press_force_kn >= 0),
    avg_mass_kg NUMERIC(10, 3) CHECK (avg_mass_kg IS NULL OR avg_mass_kg > 0),
    avg_density_kg_m3 NUMERIC(10, 2) CHECK (avg_density_kg_m3 IS NULL OR avg_density_kg_m3 > 0),
    curing_log JSONB NOT NULL DEFAULT '{}'::jsonb,
    qr_token TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'Pressed' CHECK (
        status IN ('Pressed', 'Curing', 'PendingTest', 'Released', 'Held', 'Dispatched')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_blocks_batch ON blocks (batch_id);
CREATE INDEX idx_blocks_site_status ON blocks (site_id, status, created_at DESC);
CREATE INDEX idx_blocks_released_site
    ON blocks (site_id, product_class, created_at DESC)
    WHERE status = 'Released';

CREATE TABLE quality_tests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    block_id UUID NOT NULL REFERENCES blocks(id) ON DELETE RESTRICT,
    tested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    outcome TEXT NOT NULL CHECK (outcome IN ('Pass', 'Fail')),
    assigned_product_class TEXT CHECK (
        assigned_product_class IS NULL OR assigned_product_class IN (
            'Landscaping',
            'Masonry_IS2185',
            'Paver_IS15658'
        )
    ),
    compression_mpa NUMERIC(8, 3) CHECK (compression_mpa IS NULL OR compression_mpa >= 0),
    moisture_pct NUMERIC(6, 2) CHECK (moisture_pct IS NULL OR (moisture_pct >= 0 AND moisture_pct <= 100)),
    verifier_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    lab_certificate_key TEXT,
    proof_ref TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (
        (outcome = 'Pass' AND assigned_product_class IS NOT NULL)
        OR (outcome = 'Fail')
    )
);

CREATE INDEX idx_quality_tests_block ON quality_tests (block_id, tested_at DESC);

CREATE TABLE stage_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    block_id UUID NOT NULL REFERENCES blocks(id) ON DELETE RESTRICT,
    seq_no INTEGER NOT NULL CHECK (seq_no >= 1),
    stage TEXT NOT NULL CHECK (
        stage IN ('Pressed', 'Curing', 'PendingTest', 'Released', 'Held', 'Dispatched')
    ),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    evidence_photo_key TEXT,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    prev_hash TEXT NOT NULL,
    record_hash TEXT NOT NULL,
    UNIQUE (block_id, seq_no)
);

CREATE INDEX idx_stage_records_block ON stage_records (block_id, seq_no ASC);

-- -----------------------------------------------------------------------------
-- 5. Buyers, Orders & Dispatch
-- -----------------------------------------------------------------------------

CREATE TABLE buyers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    organization_name TEXT NOT NULL,
    contact_name TEXT NOT NULL,
    delivery_district TEXT NOT NULL,
    sms_phone TEXT NOT NULL CHECK (sms_phone ~ '^\+?[0-9]{7,15}$'),
    whatsapp_phone TEXT CHECK (whatsapp_phone IS NULL OR whatsapp_phone ~ '^\+?[0-9]{7,15}$'),
    whatsapp_opt_in BOOLEAN NOT NULL DEFAULT TRUE,
    preferred_product_classes TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_buyers_site_active ON buyers (site_id, active);

CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    order_code TEXT NOT NULL UNIQUE,
    buyer_id UUID NOT NULL REFERENCES buyers(id) ON DELETE RESTRICT,
    dispatch_slip_code TEXT NOT NULL UNIQUE,
    delivery_code TEXT NOT NULL,
    dispatched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    dispatched_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    whatsapp_status TEXT NOT NULL DEFAULT 'Pending' CHECK (
        whatsapp_status IN ('Pending', 'Sent', 'ManualLink', 'Skipped', 'Failed')
    ),
    whatsapp_link TEXT,
    sms_status TEXT NOT NULL DEFAULT 'Pending' CHECK (
        sms_status IN ('Pending', 'Queued', 'Sent', 'Skipped', 'Failed')
    ),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_orders_site_dispatched ON orders (site_id, dispatched_at DESC);
CREATE INDEX idx_orders_buyer ON orders (buyer_id);

CREATE TABLE order_blocks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    block_id UUID NOT NULL UNIQUE REFERENCES blocks(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_order_blocks_order ON order_blocks (order_id);

-- -----------------------------------------------------------------------------
-- 6. Centralized Notification Config & Raspberry Pi SMS Outbox
-- -----------------------------------------------------------------------------

CREATE TABLE site_notification_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL UNIQUE REFERENCES sites(id) ON DELETE CASCADE,
    operator_alert_phones TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    sms_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    whatsapp_mode TEXT NOT NULL DEFAULT 'wa_me' CHECK (
        whatsapp_mode IN ('wa_me', 'cloud_api', 'disabled')
    ),
    sms_min_interval_s INTEGER NOT NULL DEFAULT 120 CHECK (sms_min_interval_s >= 10),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sms_outbox (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
    order_id UUID REFERENCES orders(id) ON DELETE SET NULL,
    recipient_phone TEXT NOT NULL CHECK (recipient_phone ~ '^\+?[0-9]{7,15}$'),
    message_text TEXT NOT NULL CHECK (char_length(message_text) <= 160),
    category TEXT NOT NULL DEFAULT 'dispatch' CHECK (
        category IN ('dispatch', 'failsafe_alert', 'batch_ready')
    ),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (
        status IN ('Pending', 'Claimed', 'Sent', 'Failed')
    ),
    claimed_by_device_id UUID REFERENCES edge_devices(id) ON DELETE SET NULL,
    claimed_at TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    error_detail TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_sms_outbox_pending
    ON sms_outbox (site_id, created_at ASC)
    WHERE status = 'Pending';

-- -----------------------------------------------------------------------------
-- 7. Database-Level Safety Triggers
-- -----------------------------------------------------------------------------

-- 7a. Quality Release Gate Enforcement
CREATE OR REPLACE FUNCTION enforce_release_gate()
RETURNS TRIGGER AS $$
DECLARE
    has_pass BOOLEAN;
BEGIN
    IF OLD.status = NEW.status THEN
        RETURN NEW;
    END IF;

    -- Held is permanently terminal (D-09)
    IF OLD.status = 'Held' THEN
        RAISE EXCEPTION 'Quality Release Gate violation: Held block lot % cannot transition to %',
            OLD.lot_code, NEW.status;
    END IF;

    -- Dispatched is terminal
    IF OLD.status = 'Dispatched' THEN
        RAISE EXCEPTION 'Quality Release Gate violation: Dispatched block lot % cannot transition to %',
            OLD.lot_code, NEW.status;
    END IF;

    -- Legal state machine edges
    IF NOT (
        (OLD.status = 'Pressed'     AND NEW.status = 'Curing')
        OR (OLD.status = 'Curing'      AND NEW.status = 'PendingTest')
        OR (OLD.status = 'PendingTest' AND NEW.status IN ('Released', 'Held'))
        OR (OLD.status = 'Released'    AND NEW.status = 'Dispatched')
    ) THEN
        RAISE EXCEPTION 'Quality Release Gate violation: illegal transition % -> % for lot %',
            OLD.status, NEW.status, OLD.lot_code;
    END IF;

    -- PendingTest -> Released requires recorded Pass in quality_tests + assigned product_class
    IF OLD.status = 'PendingTest' AND NEW.status = 'Released' THEN
        SELECT EXISTS (
            SELECT 1 FROM quality_tests
            WHERE block_id = NEW.id AND outcome = 'Pass'
        ) INTO has_pass;

        IF NOT has_pass THEN
            RAISE EXCEPTION 'Quality Release Gate violation: lot % requires a recorded Pass quality test before Released',
                NEW.lot_code;
        END IF;

        IF NEW.product_class IS NULL THEN
            RAISE EXCEPTION 'Quality Release Gate violation: lot % requires product_class assigned from test result (D-11)',
                NEW.lot_code;
        END IF;
    END IF;

    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_blocks_release_gate
    BEFORE UPDATE OF status ON blocks
    FOR EACH ROW
    EXECUTE FUNCTION enforce_release_gate();

-- 7b. Released-Only Order Dispatch Guard
CREATE OR REPLACE FUNCTION enforce_released_dispatch()
RETURNS TRIGGER AS $$
DECLARE
    v_block_status TEXT;
    v_block_site UUID;
    v_order_site UUID;
BEGIN
    SELECT status, site_id INTO v_block_status, v_block_site
    FROM blocks
    WHERE id = NEW.block_id;

    SELECT site_id INTO v_order_site
    FROM orders
    WHERE id = NEW.order_id;

    IF v_block_status IS DISTINCT FROM 'Released' THEN
        RAISE EXCEPTION 'Dispatch Guard violation: block % has status %, only Released blocks may be dispatched',
            NEW.block_id, v_block_status;
    END IF;

    IF v_block_site IS DISTINCT FROM v_order_site THEN
        RAISE EXCEPTION 'Tenant Guard violation: block % does not belong to order site %',
            NEW.block_id, v_order_site;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_order_blocks_released_only
    BEFORE INSERT ON order_blocks
    FOR EACH ROW
    EXECUTE FUNCTION enforce_released_dispatch();

-- 7c. Append-Only Immutability for StageRecords (Tamper Evidence)
CREATE OR REPLACE FUNCTION prevent_stage_records_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Audit Chain violation: stage_records is append-only (% forbidden)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_stage_records_immutable
    BEFORE UPDATE OR DELETE ON stage_records
    FOR EACH ROW
    EXECUTE FUNCTION prevent_stage_records_mutation();
