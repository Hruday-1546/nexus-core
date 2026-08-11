"""
Supplier Management (Foundation Core, Section 3.5)

Follows the same reference pattern as companies.py / employees.py,
including audit logging on every create/update/delete (Section 3.8).

Note: Supplier has no separate is_active column — status IS the lifecycle
field (onboarded -> approved -> suspended, Section 3.5). So "soft delete"
here means transitioning to "suspended" rather than flipping a boolean.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.core.audit import write_audit_log, model_to_dict
from app.core.events import event_bus
from app.models import Supplier, User
from app.schemas import (
    SupplierCreate, SupplierUpdate, SupplierOut,
    PaginatedResponse, SingleResponse, Meta,
    SUPPLIER_STATUS_TRANSITIONS,
)

router = APIRouter()


@router.get("", response_model=PaginatedResponse[SupplierOut])
async def list_suppliers(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List suppliers, paginated, filterable by status and/or category."""
    query = select(Supplier)
    count_query = select(func.count()).select_from(Supplier)

    if status is not None:
        query = query.where(Supplier.status == status)
        count_query = count_query.where(Supplier.status == status)
    if category is not None:
        query = query.where(Supplier.category == category)
        count_query = count_query.where(Supplier.category == category)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(Supplier.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    suppliers = result.scalars().all()

    return PaginatedResponse(
        data=[SupplierOut.model_validate(s) for s in suppliers],
        meta=Meta(total=total, limit=limit, offset=offset),
    )


@router.get("/{supplier_id}", response_model=SingleResponse[SupplierOut])
async def get_supplier(
    supplier_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    supplier = await db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return SingleResponse(data=SupplierOut.model_validate(supplier))


@router.post("", response_model=SingleResponse[SupplierOut], status_code=201)
async def create_supplier(
    payload: SupplierCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a supplier. Enforces name uniqueness among non-suspended suppliers."""
    existing = await db.execute(
        select(Supplier).where(
            func.lower(Supplier.name) == payload.name.lower(),
            Supplier.status != "suspended",
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="An active supplier with this name already exists")

    supplier = Supplier(id=uuid.uuid4(), status="onboarded", **payload.model_dump())
    db.add(supplier)
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Supplier", resource_id=supplier.id,
        action="create", new_value=model_to_dict(supplier),
    )
    await event_bus.publish(
        db, "Supplier.created", resource_type="Supplier", resource_id=supplier.id,
        payload=model_to_dict(supplier),
    )

    await db.commit()
    await db.refresh(supplier)

    return SingleResponse(data=SupplierOut.model_validate(supplier))


@router.put("/{supplier_id}", response_model=SingleResponse[SupplierOut])
async def update_supplier(
    supplier_id: uuid.UUID,
    payload: SupplierUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update supplier fields. Status changes are validated against the state machine."""
    supplier = await db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    updates = payload.model_dump(exclude_unset=True)

    if "status" in updates and updates["status"] != supplier.status:
        allowed_next = SUPPLIER_STATUS_TRANSITIONS.get(supplier.status, set())
        if updates["status"] not in allowed_next:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot transition supplier from '{supplier.status}' to '{updates['status']}'",
            )

    old_snapshot = model_to_dict(supplier)
    status_changed = "status" in updates and updates["status"] != supplier.status

    for field, value in updates.items():
        setattr(supplier, field, value)

    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Supplier", resource_id=supplier.id,
        action="update", old_value=old_snapshot, new_value=model_to_dict(supplier),
    )
    if status_changed:
        await event_bus.publish(
            db, "Supplier.status_changed", resource_type="Supplier", resource_id=supplier.id,
            payload={"old_status": old_snapshot["status"], "new_status": supplier.status},
        )
    else:
        await event_bus.publish(
            db, "Supplier.updated", resource_type="Supplier", resource_id=supplier.id,
            payload={"old": old_snapshot, "new": model_to_dict(supplier)},
        )

    await db.commit()
    await db.refresh(supplier)

    return SingleResponse(data=SupplierOut.model_validate(supplier))


@router.delete("/{supplier_id}", status_code=200, dependencies=[Depends(require_role("Admin"))])
async def delete_supplier(
    supplier_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete — transitions status to 'suspended'. Admin only. Never hard-deletes."""
    supplier = await db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    if supplier.status == "suspended":
        raise HTTPException(status_code=400, detail="Supplier is already suspended")

    old_snapshot = model_to_dict(supplier)
    supplier.status = "suspended"
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Supplier", resource_id=supplier.id,
        action="delete", old_value=old_snapshot, new_value=model_to_dict(supplier),
    )
    await event_bus.publish(
        db, "Supplier.suspended", resource_type="Supplier", resource_id=supplier.id,
        payload=model_to_dict(supplier),
    )

    await db.commit()

    return {"message": "Supplier suspended", "id": str(supplier_id)}
