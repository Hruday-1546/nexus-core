"""
Asset Management — Core Fields Only (Foundation Core, Section 3.6)

Follows the same reference pattern as companies.py / employees.py /
suppliers.py, including audit logging on every create/update/delete
(Section 3.8).

Asset-specific rules from the plan:
- asset_tag is immutable once set (Section 3.6) — enforced by simply not
  exposing it in AssetUpdate, not by a runtime check
- supplier_id, if provided, must reference an existing supplier (Section 3.7)
- Status changes go through a lifecycle state machine
- Soft delete transitions status to "decommissioned" (terminal), Admin only
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.core.audit import write_audit_log, model_to_dict
from app.core.events import event_bus
from app.models import Asset, Supplier, User
from app.schemas import (
    AssetCreate, AssetUpdate, AssetOut,
    PaginatedResponse, SingleResponse, Meta,
    ASSET_STATUS_TRANSITIONS,
)

router = APIRouter()


@router.get("", response_model=PaginatedResponse[AssetOut])
async def list_assets(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
    supplier_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List assets, paginated, filterable by status and/or supplier_id."""
    query = select(Asset)
    count_query = select(func.count()).select_from(Asset)

    if status is not None:
        query = query.where(Asset.status == status)
        count_query = count_query.where(Asset.status == status)
    if supplier_id is not None:
        query = query.where(Asset.supplier_id == supplier_id)
        count_query = count_query.where(Asset.supplier_id == supplier_id)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(Asset.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    assets = result.scalars().all()

    return PaginatedResponse(
        data=[AssetOut.model_validate(a) for a in assets],
        meta=Meta(total=total, limit=limit, offset=offset),
    )


@router.get("/tag/{asset_tag}", response_model=SingleResponse[AssetOut])
async def get_asset_by_tag(
    asset_tag: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Unique lookup by asset_tag (Section 3.6: 'Read Asset by asset_tag')."""
    result = await db.execute(select(Asset).where(Asset.asset_tag == asset_tag))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return SingleResponse(data=AssetOut.model_validate(asset))


@router.get("/{asset_id}", response_model=SingleResponse[AssetOut])
async def get_asset(
    asset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    asset = await db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return SingleResponse(data=AssetOut.model_validate(asset))


@router.post("", response_model=SingleResponse[AssetOut], status_code=201)
async def create_asset(
    payload: AssetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Register a new asset. Validates asset_tag uniqueness and supplier existence."""
    existing = await db.execute(select(Asset).where(Asset.asset_tag == payload.asset_tag))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="An asset with this asset_tag already exists")

    if payload.supplier_id is not None:
        supplier = await db.get(Supplier, payload.supplier_id)
        if supplier is None:
            raise HTTPException(status_code=404, detail="Referenced supplier not found")

    asset = Asset(id=uuid.uuid4(), status="registered", **payload.model_dump())
    db.add(asset)
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Asset", resource_id=asset.id,
        action="create", new_value=model_to_dict(asset),
    )
    await event_bus.publish(
        db, "Asset.created", resource_type="Asset", resource_id=asset.id,
        payload=model_to_dict(asset),
    )

    await db.commit()
    await db.refresh(asset)

    return SingleResponse(data=AssetOut.model_validate(asset))


@router.put("/{asset_id}", response_model=SingleResponse[AssetOut])
async def update_asset(
    asset_id: uuid.UUID,
    payload: AssetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update core fields only. asset_tag cannot be changed — it's not
    accepted by AssetUpdate at all, so there's nothing to strip here.
    """
    asset = await db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    updates = payload.model_dump(exclude_unset=True)

    if "status" in updates and updates["status"] != asset.status:
        allowed_next = ASSET_STATUS_TRANSITIONS.get(asset.status, set())
        if updates["status"] not in allowed_next:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot transition asset from '{asset.status}' to '{updates['status']}'",
            )

    if "supplier_id" in updates and updates["supplier_id"] is not None:
        supplier = await db.get(Supplier, updates["supplier_id"])
        if supplier is None:
            raise HTTPException(status_code=404, detail="Referenced supplier not found")

    old_snapshot = model_to_dict(asset)
    new_status = updates.get("status")
    status_changed = new_status is not None and new_status != asset.status

    for field, value in updates.items():
        setattr(asset, field, value)

    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Asset", resource_id=asset.id,
        action="update", old_value=old_snapshot, new_value=model_to_dict(asset),
    )
    if status_changed and new_status == "certified":
        # Named to match the domain event referenced in Section 3, Phase 3
        # ("AssetCertified") — n8n's certification workflow listens for this.
        await event_bus.publish(
            db, "Asset.certified", resource_type="Asset", resource_id=asset.id,
            payload=model_to_dict(asset),
        )
    elif status_changed:
        await event_bus.publish(
            db, "Asset.status_changed", resource_type="Asset", resource_id=asset.id,
            payload={"old_status": old_snapshot["status"], "new_status": asset.status},
        )
    else:
        await event_bus.publish(
            db, "Asset.updated", resource_type="Asset", resource_id=asset.id,
            payload={"old": old_snapshot, "new": model_to_dict(asset)},
        )

    await db.commit()
    await db.refresh(asset)

    return SingleResponse(data=AssetOut.model_validate(asset))


@router.delete("/{asset_id}", status_code=200, dependencies=[Depends(require_role("Admin"))])
async def delete_asset(
    asset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete — transitions status to 'decommissioned' (terminal). Admin only."""
    asset = await db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    if asset.status == "decommissioned":
        raise HTTPException(status_code=400, detail="Asset is already decommissioned")

    old_snapshot = model_to_dict(asset)
    asset.status = "decommissioned"
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Asset", resource_id=asset.id,
        action="delete", old_value=old_snapshot, new_value=model_to_dict(asset),
    )
    await event_bus.publish(
        db, "Asset.decommissioned", resource_type="Asset", resource_id=asset.id,
        payload=model_to_dict(asset),
    )

    await db.commit()

    return {"message": "Asset decommissioned", "id": str(asset_id)}
