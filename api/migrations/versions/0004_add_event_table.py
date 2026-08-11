"""Add event table for event emission infrastructure

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "event",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("delivery_error", sa.Text(), nullable=True),
        schema="foundation",
    )
    op.create_index("ix_event_type", "event", ["event_type"], schema="foundation")
    op.create_index("ix_event_status", "event", ["status"], schema="foundation")
    op.create_index("ix_event_resource_id", "event", ["resource_id"], schema="foundation")
    op.create_index("ix_event_created_at", "event", ["created_at"], schema="foundation")


def downgrade() -> None:
    op.drop_index("ix_event_created_at", table_name="event", schema="foundation")
    op.drop_index("ix_event_resource_id", table_name="event", schema="foundation")
    op.drop_index("ix_event_status", table_name="event", schema="foundation")
    op.drop_index("ix_event_type", table_name="event", schema="foundation")
    op.drop_table("event", schema="foundation")
