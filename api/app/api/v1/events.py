"""
Event log retrieval (Phase 2, Section 9). Lets you inspect what's been
emitted and whether n8n actually received it — useful while wiring up
new workflows, since a "pending" or "failed" status tells you exactly
where to look.
"""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models import Event
from app.schemas import EventOut, PaginatedResponse, Meta

router = APIRouter()


@router.get("", response_model=PaginatedResponse[EventOut], dependencies=[Depends(require_role("Admin"))])
async def list_events(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    event_type: str | None = Query(default=None),
    resource_id: str | None = Query(default=None),
    status: str | None = Query(default=None, description="pending | delivered | failed"),
    db: AsyncSession = Depends(get_db),
):
    """List emitted events, newest first. Admin only."""
    query = select(Event)
    count_query = select(func.count()).select_from(Event)

    filters = []
    if event_type is not None:
        filters.append(Event.event_type == event_type)
    if resource_id is not None:
        filters.append(Event.resource_id == resource_id)
    if status is not None:
        filters.append(Event.status == status)

    for f in filters:
        query = query.where(f)
        count_query = count_query.where(f)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(Event.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    events = result.scalars().all()

    return PaginatedResponse(
        data=[EventOut.model_validate(e) for e in events],
        meta=Meta(total=total, limit=limit, offset=offset),
    )
