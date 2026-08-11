"""Add company_id to user for multi-tenant context propagation

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "user",
        sa.Column("company_id", UUID(as_uuid=True), sa.ForeignKey("foundation.company.id"), nullable=True),
        schema="foundation",
    )
    op.create_index("ix_user_company_id", "user", ["company_id"], schema="foundation")


def downgrade() -> None:
    op.drop_index("ix_user_company_id", table_name="user", schema="foundation")
    op.drop_column("user", "company_id", schema="foundation")
