"""
Canonical Foundation Core models — Company, Employee, Supplier, Asset.
These live in the `foundation` schema, per the architecture plan's
principle of schema-boundary decoupling (Section 2, Principle 2).

Only Foundation Core's own API layer touches these models directly.
Every other module goes through the Core SDK instead.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, Boolean, DateTime, ForeignKey, Numeric, Text
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

FOUNDATION_SCHEMA = "foundation"


class Company(Base):
    __tablename__ = "company"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    company_type = Column(String(20), nullable=False, default="internal")  # internal | external
    address = Column(Text, nullable=True)
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)  # soft delete flag
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    employees = relationship("Employee", back_populates="company")


class Employee(Base):
    __tablename__ = "employee"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id = Column(UUID(as_uuid=True), ForeignKey(f"{FOUNDATION_SCHEMA}.company.id"), nullable=False)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)  # unique per company, enforced via composite index
    role = Column(String(50), nullable=True)  # Admin, Operator, Read-Only
    department = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="onboarded")
    # state machine: onboarded -> active -> on_leave -> exited
    user_id = Column(UUID(as_uuid=True), nullable=True)  # link to future User/Identity table
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    company = relationship("Company", back_populates="employees")


class Supplier(Base):
    __tablename__ = "supplier"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    terms = Column(Text, nullable=True)
    rating = Column(Numeric(3, 2), nullable=True)  # e.g. 4.50
    category = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="onboarded")
    # state machine: onboarded -> approved -> suspended
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    assets = relationship("Asset", back_populates="supplier")


class Asset(Base):
    __tablename__ = "asset"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_tag = Column(String(100), nullable=False, unique=True)  # immutable once set
    manufacturer = Column(String(255), nullable=False)
    model = Column(String(255), nullable=False)
    serial_number = Column(String(255), nullable=True)
    supplier_id = Column(UUID(as_uuid=True), ForeignKey(f"{FOUNDATION_SCHEMA}.supplier.id"), nullable=True)
    status = Column(String(30), nullable=False, default="registered")
    # lifecycle: registered -> in_repair -> certified -> ...
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    supplier = relationship("Supplier", back_populates="assets")


class User(Base):
    """
    Identity/login account — separate from Employee per Section 3.10
    ("User account linking to Employee"). A User is who logs in; an
    Employee is HR/org data. One User can optionally link to one Employee.
    """
    __tablename__ = "user"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="Operator")  # Admin | Operator | Read-Only
    employee_id = Column(UUID(as_uuid=True), ForeignKey(f"{FOUNDATION_SCHEMA}.employee.id"), nullable=True)
    company_id = Column(UUID(as_uuid=True), ForeignKey(f"{FOUNDATION_SCHEMA}.company.id"), nullable=True)
    # ^ Multi-tenant context (Section 9, CSF #6): which tenant this user
    # belongs to. Nullable and NOT YET ENFORCED anywhere — Casterly is
    # single-tenant today; this column exists so the JWT can start carrying
    # the claim ahead of Command Center's multi-tenant rollout (Q4), per the
    # plan's own instruction to "add company_id scoping now, even if not
    # enforced."
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class RevokedToken(Base):
    """
    Tracks revoked JWTs by their unique `jti` claim, so logout can
    invalidate a token before its natural expiry (Section 3.1:
    "Token revocation tracking").
    """
    __tablename__ = "revoked_token"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    jti = Column(String(64), primary_key=True)
    revoked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)


class AuditLog(Base):
    """
    Immutable audit trail (Section 3.8). Rows are only ever inserted,
    never updated or deleted — "Audit record immutability" is enforced
    by convention: no route in this codebase issues an UPDATE or DELETE
    against this table.

    user_id is nullable because failed login attempts and unauthenticated
    403s happen before we know who (if anyone legitimate) made the request.
    """
    __tablename__ = "audit_log"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    resource_type = Column(String(50), nullable=False)  # "Company", "Employee", "Auth", etc.
    resource_id = Column(String(64), nullable=True)  # stored as string — not all actions have a resource UUID
    action = Column(String(50), nullable=False)  # "create", "update", "delete", "login_success", "login_failure", "access_denied"
    old_value = Column(Text, nullable=True)  # JSON-encoded snapshot before the change
    new_value = Column(Text, nullable=True)  # JSON-encoded snapshot after the change
    ip_address = Column(String(64), nullable=True)
    trace_id = Column(String(32), nullable=True)  # correlates to the request that caused this


class Event(Base):
    """
    Event emission log (Phase 2, Section 9: "Event emission infrastructure
    (Company.created, Asset.created, etc.)"). Distinct from AuditLog:
    AuditLog is a compliance/who-did-what trail; Event is the orchestration
    signal n8n (or other future consumers) react to.

    Every event is durably recorded here BEFORE delivery is attempted, so a
    down or not-yet-configured n8n workflow never causes an event to be lost
    — it just sits as "pending" until something consumes it.
    """
    __tablename__ = "event"
    __table_args__ = {"schema": FOUNDATION_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type = Column(String(100), nullable=False)  # "Company.created", "Asset.status_changed", etc.
    resource_type = Column(String(50), nullable=False)
    resource_id = Column(String(64), nullable=True)
    payload = Column(Text, nullable=False)  # JSON-encoded event data
    status = Column(String(20), nullable=False, default="pending")  # pending | delivered | failed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    delivered_at = Column(DateTime, nullable=True)
    delivery_error = Column(Text, nullable=True)
    trace_id = Column(String(32), nullable=True)  # correlates to the request that caused this  # so old rows can be pruned later
