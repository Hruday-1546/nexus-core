"""Add user and revoked_token tables for JWT auth

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- User (Section 3.1 / 3.10: login identity, separate from Employee) ---
    op.create_table(
        "user",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default="Operator"),
        sa.Column("employee_id", UUID(as_uuid=True), sa.ForeignKey("foundation.employee.id"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        schema="foundation",
    )
    op.create_unique_constraint("uq_user_email", "user", ["email"], schema="foundation")

    # --- Revoked token tracking (Section 3.1: "Token revocation tracking") ---
    op.create_table(
        "revoked_token",
        sa.Column("jti", sa.String(64), primary_key=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        schema="foundation",
    )
    op.create_index(
        "ix_revoked_token_expires_at", "revoked_token", ["expires_at"], schema="foundation"
    )


def downgrade() -> None:
    op.drop_index("ix_revoked_token_expires_at", table_name="revoked_token", schema="foundation")
    op.drop_table("revoked_token", schema="foundation")
    op.drop_table("user", schema="foundation")
