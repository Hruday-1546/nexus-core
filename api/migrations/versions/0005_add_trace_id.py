"""Add trace_id to audit_log and event for distributed tracing

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("audit_log", sa.Column("trace_id", sa.String(32), nullable=True), schema="foundation")
    op.add_column("event", sa.Column("trace_id", sa.String(32), nullable=True), schema="foundation")
    op.create_index("ix_audit_log_trace_id", "audit_log", ["trace_id"], schema="foundation")
    op.create_index("ix_event_trace_id", "event", ["trace_id"], schema="foundation")


def downgrade() -> None:
    op.drop_index("ix_event_trace_id", table_name="event", schema="foundation")
    op.drop_index("ix_audit_log_trace_id", table_name="audit_log", schema="foundation")
    op.drop_column("event", "trace_id", schema="foundation")
    op.drop_column("audit_log", "trace_id", schema="foundation")
