"""Company Management (Foundation Core, Section 3.3)"""
from fastapi import APIRouter

router = APIRouter()


@router.get("")
async def list_companies():
    """TODO: paginated list of companies."""
    return {"data": [], "meta": {"total": 0}}


@router.get("/{company_id}")
async def get_company(company_id: str):
    """TODO: fetch company by ID."""
    return {"data": None}


@router.post("")
async def create_company():
    """TODO: create company (internal vs external)."""
    return {"message": "TODO: implement create_company"}


@router.put("/{company_id}")
async def update_company(company_id: str):
    """TODO: update company details."""
    return {"message": "TODO: implement update_company"}


@router.delete("/{company_id}")
async def delete_company(company_id: str):
    """TODO: soft delete (mark inactive)."""
    return {"message": "TODO: implement soft delete"}
