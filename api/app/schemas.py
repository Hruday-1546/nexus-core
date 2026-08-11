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
