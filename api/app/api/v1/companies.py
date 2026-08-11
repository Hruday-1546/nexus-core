"""
Company Management (Foundation Core, Section 3.3)

This is the reference implementation other modules' endpoints
(employees, suppliers, assets) follow the same pattern as:
- All reads/writes require a valid JWT (get_current_user)
- Writes that remove data use soft delete (is_active=False), never a real DELETE
- List endpoints are paginated and return {data, meta}
- Single-resource endpoints return {data}
- Destructive/admin-sensitive actions (delete) require the Admin role
- Every create/update/delete writes an audit row in the same transaction
  as the change itself (Section 3.8)
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.core.audit import write_audit_log, model_to_dict
from app.core.events import event_bus
from app.models import Company, User
from app.schemas import CompanyCreate, CompanyUpdate, CompanyOut, PaginatedResponse, SingleResponse, Meta

router = APIRouter()


@router.get("", response_model=PaginatedResponse[CompanyOut])
async def list_companies(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List companies, paginated, optionally filtered by is_active."""
    query = select(Company)
    count_query = select(func.count()).select_from(Company)

    if is_active is not None:
        query = query.where(Company.is_active == is_active)
        count_query = count_query.where(Company.is_active == is_active)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(Company.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    companies = result.scalars().all()

    return PaginatedResponse(
        data=[CompanyOut.model_validate(c) for c in companies],
        meta=Meta(total=total, limit=limit, offset=offset),
    )


@router.get("/{company_id}", response_model=SingleResponse[CompanyOut])
async def get_company(
    company_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch a single company by ID."""
    company = await db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return SingleResponse(data=CompanyOut.model_validate(company))


@router.post("", response_model=SingleResponse[CompanyOut], status_code=201)
async def create_company(
    payload: CompanyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a company. Enforces name uniqueness among active companies."""
    existing = await db.execute(
        select(Company).where(func.lower(Company.name) == payload.name.lower(), Company.is_active.is_(True))
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="An active company with this name already exists")

    company = Company(id=uuid.uuid4(), **payload.model_dump())
    db.add(company)
    await db.flush()  # assigns/confirms DB-side defaults before we snapshot it

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Company", resource_id=company.id,
        action="create", new_value=model_to_dict(company),
    )
    await event_bus.publish(
        db, "Company.created", resource_type="Company", resource_id=company.id,
        payload=model_to_dict(company),
    )

    await db.commit()
    await db.refresh(company)

    return SingleResponse(data=CompanyOut.model_validate(company))


@router.put("/{company_id}", response_model=SingleResponse[CompanyOut])
async def update_company(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update company fields. Only provided fields are changed."""
    company = await db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")

    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates:
        existing = await db.execute(
            select(Company).where(
                func.lower(Company.name) == updates["name"].lower(),
                Company.is_active.is_(True),
                Company.id != company_id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(status_code=409, detail="An active company with this name already exists")

    old_snapshot = model_to_dict(company)

    for field, value in updates.items():
        setattr(company, field, value)

    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Company", resource_id=company.id,
        action="update", old_value=old_snapshot, new_value=model_to_dict(company),
    )
    await event_bus.publish(
        db, "Company.updated", resource_type="Company", resource_id=company.id,
        payload={"old": old_snapshot, "new": model_to_dict(company)},
    )

    await db.commit()
    await db.refresh(company)

    return SingleResponse(data=CompanyOut.model_validate(company))


@router.delete("/{company_id}", status_code=200, dependencies=[Depends(require_role("Admin"))])
async def delete_company(
    company_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete — marks the company inactive. Admin only. Never hard-deletes."""
    company = await db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")

    old_snapshot = model_to_dict(company)
    company.is_active = False
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Company", resource_id=company.id,
        action="delete", old_value=old_snapshot, new_value=model_to_dict(company),
    )
    await event_bus.publish(
        db, "Company.deactivated", resource_type="Company", resource_id=company.id,
        payload=model_to_dict(company),
    )

    await db.commit()

    return {"message": "Company deactivated", "id": str(company_id)}
