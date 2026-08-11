"""Add audit_log table

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_log",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("timestamp", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        schema="foundation",
    )
    # Indexes matching the retrieval patterns in Section 3.8:
    # "filtering by resource_id / user_id / date range / action type"
    op.create_index("ix_audit_log_resource_id", "audit_log", ["resource_id"], schema="foundation")
    op.create_index("ix_audit_log_user_id", "audit_log", ["user_id"], schema="foundation")
    op.create_index("ix_audit_log_timestamp", "audit_log", ["timestamp"], schema="foundation")
    op.create_index("ix_audit_log_action", "audit_log", ["action"], schema="foundation")


def downgrade() -> None:
    op.drop_index("ix_audit_log_action", table_name="audit_log", schema="foundation")
    op.drop_index("ix_audit_log_timestamp", table_name="audit_log", schema="foundation")
    op.drop_index("ix_audit_log_user_id", table_name="audit_log", schema="foundation")
    op.drop_index("ix_audit_log_resource_id", table_name="audit_log", schema="foundation")
    op.drop_table("audit_log", schema="foundation")
