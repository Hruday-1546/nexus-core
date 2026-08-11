"""Initial Foundation Core schema — Company, Employee, Supplier, Asset

Revision ID: 0001
Revises:
Create Date: 2026-08-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Foundation Core owns its own schema namespace, per Section 2 Principle 2
    # ("Schema boundaries keep modules decoupled without separate infrastructure").
    op.execute("CREATE SCHEMA IF NOT EXISTS foundation")

    # --- Company (Section 3.3) ---
    op.create_table(
        "company",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("company_type", sa.String(20), nullable=False, server_default="internal"),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("contact_email", sa.String(255), nullable=True),
        sa.Column("contact_phone", sa.String(50), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        schema="foundation",
    )

    # --- Employee (Section 3.4) ---
    op.create_table(
        "employee",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("company_id", UUID(as_uuid=True), sa.ForeignKey("foundation.company.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=True),
        sa.Column("department", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="onboarded"),
        sa.Column("user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        schema="foundation",
    )
    # Email uniqueness is per-company, not global (Section 3.4: "Email uniqueness per Company")
    op.create_unique_constraint(
        "uq_employee_company_email", "employee", ["company_id", "email"], schema="foundation"
    )

    # --- Supplier (Section 3.5) ---
    op.create_table(
        "supplier",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("contact_email", sa.String(255), nullable=True),
        sa.Column("contact_phone", sa.String(50), nullable=True),
        sa.Column("terms", sa.Text(), nullable=True),
        sa.Column("rating", sa.Numeric(3, 2), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="onboarded"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        schema="foundation",
    )

    # --- Asset (Section 3.6) ---
    op.create_table(
        "asset",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_tag", sa.String(100), nullable=False),
        sa.Column("manufacturer", sa.String(255), nullable=False),
        sa.Column("model", sa.String(255), nullable=False),
        sa.Column("serial_number", sa.String(255), nullable=True),
        sa.Column("supplier_id", UUID(as_uuid=True), sa.ForeignKey("foundation.supplier.id"), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="registered"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        schema="foundation",
    )
    # asset_tag uniqueness (Section 3.6: "Asset asset_tag uniqueness validation")
    op.create_unique_constraint("uq_asset_tag", "asset", ["asset_tag"], schema="foundation")

    # Indexes for the lookups explicitly listed in the API endpoint spec (Section 3, endpoints)
    op.create_index("ix_employee_company_id", "employee", ["company_id"], schema="foundation")
    op.create_index("ix_asset_supplier_id", "asset", ["supplier_id"], schema="foundation")
    op.create_index("ix_asset_status", "asset", ["status"], schema="foundation")
    op.create_index("ix_supplier_status", "supplier", ["status"], schema="foundation")


def downgrade() -> None:
    op.drop_index("ix_supplier_status", table_name="supplier", schema="foundation")
    op.drop_index("ix_asset_status", table_name="asset", schema="foundation")
    op.drop_index("ix_asset_supplier_id", table_name="asset", schema="foundation")
    op.drop_index("ix_employee_company_id", table_name="employee", schema="foundation")

    op.drop_table("asset", schema="foundation")
    op.drop_table("supplier", schema="foundation")
    op.drop_table("employee", schema="foundation")
    op.drop_table("company", schema="foundation")

    op.execute("DROP SCHEMA IF EXISTS foundation")
