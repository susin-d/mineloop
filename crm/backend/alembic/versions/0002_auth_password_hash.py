"""Add password_hash to users for first-party FastAPI auth (Neon DB only).

Revision ID: 0002_auth_password_hash
Revises: 0001_initial
Create Date: 2026-12-08
"""

from __future__ import annotations

from alembic import op

revision = "0002_auth_password_hash"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE users
            ADD COLUMN IF NOT EXISTS password_hash TEXT;
        ALTER TABLE users
            ALTER COLUMN auth_user_id DROP NOT NULL;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE users
            DROP COLUMN IF EXISTS password_hash;
        """
    )
