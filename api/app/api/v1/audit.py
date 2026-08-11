"""
Audit retrieval (Section 3.8: "Audit retrieval by resource_id",
"Audit filtering by user_id/date range/action type", "Audit record ordering").

Admin-only — audit data includes who-did-what across the whole system,
which is itself sensitive.
"""
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models import AuditLog
from app.schemas import AuditLogOut, PaginatedResponse, Meta

router = APIRouter()


@router.get("", response_model=PaginatedResponse[AuditLogOut], dependencies=[Depends(require_role("Admin"))])
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    resource_type: str | None = Query(default=None),
    resource_id: str | None = Query(default=None),
    user_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    start_date: datetime | None = Query(default=None, description="Filter to entries at/after this timestamp"),
    end_date: datetime | None = Query(default=None, description="Filter to entries at/before this timestamp"),
    db: AsyncSession = Depends(get_db),
):
    """
    List audit log entries, newest first, filterable by resource_type,
    resource_id, user_id, action, and a date range. Admin only.
    """
    query = select(AuditLog)
    count_query = select(func.count()).select_from(AuditLog)

    filters = []
    if resource_type is not None:
        filters.append(AuditLog.resource_type == resource_type)
    if resource_id is not None:
        filters.append(AuditLog.resource_id == resource_id)
    if user_id is not None:
        filters.append(AuditLog.user_id == user_id)
    if action is not None:
        filters.append(AuditLog.action == action)
    if start_date is not None:
        filters.append(AuditLog.timestamp >= start_date)
    if end_date is not None:
        filters.append(AuditLog.timestamp <= end_date)

    for f in filters:
        query = query.where(f)
        count_query = count_query.where(f)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(AuditLog.timestamp.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    logs = result.scalars().all()

    return PaginatedResponse(
        data=[AuditLogOut.model_validate(log) for log in logs],
        meta=Meta(total=total, limit=limit, offset=offset),
    )
