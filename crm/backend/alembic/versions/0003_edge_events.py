"""Hub event outbox store, edge streams and device registry (D-26, D-36, D-37).

Revision ID: 0003_edge_events
Revises: 0002_auth_password_hash
Create Date: 2026-12-11
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0003_edge_events"
down_revision = "0002_auth_password_hash"
branch_labels = None
depends_on = None

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "schema" / "002_edge_events.sql"


def upgrade() -> None:
    op.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_hub_events_immutable ON hub_events;
        DROP FUNCTION IF EXISTS prevent_hub_event_rewrite();
        DROP TABLE IF EXISTS hub_events;
        DROP TABLE IF EXISTS edge_streams;
        ALTER TABLE sms_outbox DROP COLUMN IF EXISTS attempts;
        ALTER TABLE edge_devices
            DROP COLUMN IF EXISTS agent_version,
            DROP COLUMN IF EXISTS status_snapshot,
            DROP COLUMN IF EXISTS status_at;
        """
    )
