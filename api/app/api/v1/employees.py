"""Employee Management (Foundation Core, Section 3.4)"""
from fastapi import APIRouter

router = APIRouter()


@router.get("")
async def list_employees():
    """TODO: list employees by company, filterable, paginated."""
    return {"data": [], "meta": {"total": 0}}


@router.get("/{employee_id}")
async def get_employee(employee_id: str):
    """TODO: fetch employee by ID."""
    return {"data": None}


@router.post("")
async def create_employee():
    """TODO: create employee, link to Company, assign role, set status."""
    return {"message": "TODO: implement create_employee"}


@router.put("/{employee_id}")
async def update_employee(employee_id: str):
    """TODO: update name/email/role/department."""
    return {"message": "TODO: implement update_employee"}


@router.delete("/{employee_id}")
async def delete_employee(employee_id: str):
    """TODO: soft delete (mark as exited)."""
    return {"message": "TODO: implement soft delete"}
