"""Operator measurements and pending loads."""

import sqlalchemy as sa

from alembic import op

revision = "0004_operator"
down_revision = "0003_edge_events"


def upgrade():
    op.create_table(
        "cube_readings",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("block_id", sa.Uuid, sa.ForeignKey("blocks.id"), nullable=False, index=True),
        sa.Column("actor_id", sa.Uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("cube", sa.Integer, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("value", sa.Numeric(10, 3), nullable=False),
        sa.Column("photo", sa.LargeBinary),
        sa.Column("recorded", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "dispatch_loads",
        sa.Column("block_id", sa.Uuid, sa.ForeignKey("blocks.id"), primary_key=True),
        sa.Column("buyer_id", sa.Uuid, sa.ForeignKey("buyers.id"), nullable=False),
        sa.Column("actor_id", sa.Uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("due", sa.DateTime(timezone=True), nullable=False),
    )
    if op.get_bind().dialect.name == "postgresql":
        for table in ("cube_readings", "dispatch_loads"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            for role in ("anon", "authenticated"):
                op.execute(
                    f"DO $$ BEGIN IF EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') THEN REVOKE ALL ON {table} FROM {role}; END IF; END $$"
                )


def downgrade():
    op.drop_table("dispatch_loads")
    op.drop_table("cube_readings")
