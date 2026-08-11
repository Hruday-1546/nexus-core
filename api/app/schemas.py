"""
Pydantic schemas — request/response shapes for the API layer.
Kept separate from app/models.py (the DB layer) so the two can evolve
independently, per the API-First principle in Section 7 of the plan.
"""
import uuid
from datetime import datetime
from typing import Optional, List, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Meta(BaseModel):
    total: int
    limit: int
    offset: int


class PaginatedResponse(BaseModel, Generic[T]):
    data: List[T]
    meta: Meta


class SingleResponse(BaseModel, Generic[T]):
    data: T


# --- Company ---

class CompanyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    company_type: str = Field(default="internal", pattern="^(internal|external)$")
    address: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = Field(default=None, max_length=50)


class CompanyUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    company_type: Optional[str] = Field(default=None, pattern="^(internal|external)$")
    address: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = Field(default=None, max_length=50)


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    company_type: str
    address: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True  # allows Pydantic to read directly from the SQLAlchemy model


# --- Employee ---

EMPLOYEE_STATUSES = ("onboarded", "active", "on_leave", "exited")

# State machine per Section 3.4: onboarded -> active -> on_leave -> exited.
# on_leave can return to active; exited is terminal.
EMPLOYEE_STATUS_TRANSITIONS = {
    "onboarded": {"active", "exited"},
    "active": {"on_leave", "exited"},
    "on_leave": {"active", "exited"},
    "exited": set(),  # terminal — no transitions out
}


class EmployeeCreate(BaseModel):
    company_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)
    role: Optional[str] = Field(default=None, max_length=50)
    department: Optional[str] = Field(default=None, max_length=100)


class EmployeeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    email: Optional[str] = Field(default=None, min_length=3, max_length=255)
    role: Optional[str] = Field(default=None, max_length=50)
    department: Optional[str] = Field(default=None, max_length=100)
    status: Optional[str] = Field(default=None, pattern="^(onboarded|active|on_leave|exited)$")


class EmployeeOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    name: str
    email: str
    role: Optional[str]
    department: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Supplier ---

SUPPLIER_STATUSES = ("onboarded", "approved", "suspended")

# State machine per Section 3.5: onboarded -> approved -> suspended.
# A suspended supplier can be reinstated back to approved after review.
SUPPLIER_STATUS_TRANSITIONS = {
    "onboarded": {"approved", "suspended"},
    "approved": {"suspended"},
    "suspended": {"approved"},
}


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = Field(default=None, max_length=50)
    terms: Optional[str] = None
    rating: Optional[float] = Field(default=None, ge=0, le=5)
    category: Optional[str] = Field(default=None, max_length=100)


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = Field(default=None, max_length=50)
    terms: Optional[str] = None
    rating: Optional[float] = Field(default=None, ge=0, le=5)
    category: Optional[str] = Field(default=None, max_length=100)
    status: Optional[str] = Field(default=None, pattern="^(onboarded|approved|suspended)$")


class SupplierOut(BaseModel):
    id: uuid.UUID
    name: str
    contact_email: Optional[str]
    contact_phone: Optional[str]
    terms: Optional[str]
    rating: Optional[float]
    category: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Asset ---

ASSET_STATUSES = ("registered", "in_repair", "certified", "decommissioned")

# State machine per Section 3.6. certified -> in_repair covers a certified
# unit failing a later inspection and needing rework. decommissioned is terminal.
ASSET_STATUS_TRANSITIONS = {
    "registered": {"in_repair", "decommissioned"},
    "in_repair": {"certified", "decommissioned"},
    "certified": {"in_repair", "decommissioned"},
    "decommissioned": set(),
}


class AssetCreate(BaseModel):
    asset_tag: str = Field(..., min_length=1, max_length=100)
    manufacturer: str = Field(..., min_length=1, max_length=255)
    model: str = Field(..., min_length=1, max_length=255)
    serial_number: Optional[str] = Field(default=None, max_length=255)
    supplier_id: Optional[uuid.UUID] = None


class AssetUpdate(BaseModel):
    # asset_tag is deliberately NOT here — Section 3.6: "Asset immutability
    # rules (asset_tag cannot be changed)". Omitting it from the schema
    # makes it structurally impossible to change via this endpoint, rather
    # than relying on a runtime check that could be forgotten later.
    manufacturer: Optional[str] = Field(default=None, min_length=1, max_length=255)
    model: Optional[str] = Field(default=None, min_length=1, max_length=255)
    serial_number: Optional[str] = Field(default=None, max_length=255)
    supplier_id: Optional[uuid.UUID] = None
    status: Optional[str] = Field(default=None, pattern="^(registered|in_repair|certified|decommissioned)$")


class AssetOut(BaseModel):
    id: uuid.UUID
    asset_tag: str
    manufacturer: str
    model: str
    serial_number: Optional[str]
    supplier_id: Optional[uuid.UUID]
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Audit Log ---

class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    timestamp: datetime
    resource_type: str
    resource_id: Optional[str]
    action: str
    old_value: Optional[str]
    new_value: Optional[str]
    ip_address: Optional[str]
    trace_id: Optional[str]

    class Config:
        from_attributes = True


# --- Event Log ---

class EventOut(BaseModel):
    id: uuid.UUID
    event_type: str
    resource_type: str
    resource_id: Optional[str]
    payload: str
    status: str
    created_at: datetime
    delivered_at: Optional[datetime]
    delivery_error: Optional[str]
    trace_id: Optional[str]

    class Config:
        from_attributes = True
