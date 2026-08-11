"""Supplier Management (Foundation Core, Section 3.5)"""
from fastapi import APIRouter

router = APIRouter()


@router.get("")
async def list_suppliers():
    """TODO: filtered, paginated supplier list."""
    return {"data": [], "meta": {"total": 0}}


@router.get("/{supplier_id}")
async def get_supplier(supplier_id: str):
    """TODO: fetch supplier by ID."""
    return {"data": None}


@router.post("")
async def create_supplier():
    """TODO: create supplier (name, contact, terms)."""
    return {"message": "TODO: implement create_supplier"}


@router.put("/{supplier_id}")
async def update_supplier(supplier_id: str):
    """TODO: update contact/terms/rating/category."""
    return {"message": "TODO: implement update_supplier"}


@router.delete("/{supplier_id}")
async def delete_supplier(supplier_id: str):
    """TODO: soft delete supplier."""
    return {"message": "TODO: implement soft delete"}
