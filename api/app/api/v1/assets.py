"""Asset Management — Core Fields Only (Foundation Core, Section 3.6)"""
from fastapi import APIRouter

router = APIRouter()


@router.get("")
async def list_assets():
    """TODO: list assets, filterable, paginated, sorted."""
    return {"data": [], "meta": {"total": 0}}


@router.get("/{asset_id}")
async def get_asset(asset_id: str):
    """TODO: fetch asset by ID."""
    return {"data": None}


@router.get("/tag/{asset_tag}")
async def get_asset_by_tag(asset_tag: str):
    """TODO: unique lookup by asset_tag."""
    return {"data": None}


@router.post("")
async def create_asset():
    """TODO: register new asset (asset_tag, manufacturer, model, serial, supplier_id)."""
    return {"message": "TODO: implement create_asset"}


@router.put("/{asset_id}")
async def update_asset(asset_id: str):
    """TODO: update core fields only. asset_tag is immutable."""
    return {"message": "TODO: implement update_asset"}


@router.delete("/{asset_id}")
async def delete_asset(asset_id: str):
    """TODO: soft delete asset."""
    return {"message": "TODO: implement soft delete"}
