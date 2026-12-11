"""Initial MineLoop CRM schema + database safety triggers.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08
"""

from __future__ import annotations

from pathlib import Path
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "schema" / "001_initial_schema.sql"


def upgrade() -> None:
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    op.execute(sql)


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_stage_records_immutable ON stage_records;
        DROP FUNCTION IF EXISTS prevent_stage_records_mutation();
        DROP TRIGGER IF EXISTS trg_order_blocks_released_only ON order_blocks;
        DROP FUNCTION IF EXISTS enforce_released_dispatch();
        DROP TRIGGER IF EXISTS trg_blocks_release_gate ON blocks;
        DROP FUNCTION IF EXISTS enforce_release_gate();
        DROP TABLE IF EXISTS sms_outbox CASCADE;
        DROP TABLE IF EXISTS site_notification_configs CASCADE;
        DROP TABLE IF EXISTS order_blocks CASCADE;
        DROP TABLE IF EXISTS orders CASCADE;
        DROP TABLE IF EXISTS buyers CASCADE;
        DROP TABLE IF EXISTS stage_records CASCADE;
        DROP TABLE IF EXISTS quality_tests CASCADE;
        DROP TABLE IF EXISTS blocks CASCADE;
        DROP TABLE IF EXISTS water_telemetry CASCADE;
        DROP TABLE IF EXISTS batches CASCADE;
        DROP TABLE IF EXISTS co2_emission_factors CASCADE;
        DROP TABLE IF EXISTS product_lines CASCADE;
        DROP TABLE IF EXISTS edge_devices CASCADE;
        DROP TABLE IF EXISTS site_memberships CASCADE;
        DROP TABLE IF EXISTS users CASCADE;
        DROP TABLE IF EXISTS sites CASCADE;
        """
    )
