"""
Employee Management (Foundation Core, Section 3.4)

Follows the same reference pattern as companies.py, including audit
logging on every create/update/delete (Section 3.8).

Employee-specific rules from the plan:
- Email uniqueness is per-company, not global (Section 3.4)
- company_id must reference an existing, active company (Section 3.7: reference integrity)
- Status transitions are constrained (Section 3.4: "Status transition validation")
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.core.audit import write_audit_log, model_to_dict
from app.core.events import event_bus
from app.models import Employee, Company, User
from app.schemas import (
    EmployeeCreate, EmployeeUpdate, EmployeeOut,
    PaginatedResponse, SingleResponse, Meta,
    EMPLOYEE_STATUS_TRANSITIONS,
)

router = APIRouter()


@router.get("", response_model=PaginatedResponse[EmployeeOut])
async def list_employees(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    company_id: uuid.UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List employees, paginated, filterable by company_id and/or status."""
    query = select(Employee)
    count_query = select(func.count()).select_from(Employee)

    if company_id is not None:
        query = query.where(Employee.company_id == company_id)
        count_query = count_query.where(Employee.company_id == company_id)
    if status is not None:
        query = query.where(Employee.status == status)
        count_query = count_query.where(Employee.status == status)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(Employee.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    employees = result.scalars().all()

    return PaginatedResponse(
        data=[EmployeeOut.model_validate(e) for e in employees],
        meta=Meta(total=total, limit=limit, offset=offset),
    )


@router.get("/{employee_id}", response_model=SingleResponse[EmployeeOut])
async def get_employee(
    employee_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    return SingleResponse(data=EmployeeOut.model_validate(employee))


@router.post("", response_model=SingleResponse[EmployeeOut], status_code=201)
async def create_employee(
    payload: EmployeeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create an employee. Validates the company exists and email is unique within it."""
    company = await db.get(Company, payload.company_id)
    if company is None or not company.is_active:
        raise HTTPException(status_code=404, detail="Company not found or inactive")

    existing = await db.execute(
        select(Employee).where(
            Employee.company_id == payload.company_id,
            func.lower(Employee.email) == payload.email.lower(),
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="An employee with this email already exists in this company")

    employee = Employee(id=uuid.uuid4(), status="onboarded", **payload.model_dump())
    db.add(employee)
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Employee", resource_id=employee.id,
        action="create", new_value=model_to_dict(employee),
    )
    await event_bus.publish(
        db, "Employee.created", resource_type="Employee", resource_id=employee.id,
        payload=model_to_dict(employee),
    )

    await db.commit()
    await db.refresh(employee)

    return SingleResponse(data=EmployeeOut.model_validate(employee))


@router.put("/{employee_id}", response_model=SingleResponse[EmployeeOut])
async def update_employee(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update employee fields. Status changes are validated against the state machine."""
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    updates = payload.model_dump(exclude_unset=True)

    if "status" in updates and updates["status"] != employee.status:
        allowed_next = EMPLOYEE_STATUS_TRANSITIONS.get(employee.status, set())
        if updates["status"] not in allowed_next:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot transition employee from '{employee.status}' to '{updates['status']}'",
            )

    if "email" in updates:
        existing = await db.execute(
            select(Employee).where(
                Employee.company_id == employee.company_id,
                func.lower(Employee.email) == updates["email"].lower(),
                Employee.id != employee_id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(status_code=409, detail="An employee with this email already exists in this company")

    old_snapshot = model_to_dict(employee)
    status_changed = "status" in updates and updates["status"] != employee.status

    for field, value in updates.items():
        setattr(employee, field, value)

    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Employee", resource_id=employee.id,
        action="update", old_value=old_snapshot, new_value=model_to_dict(employee),
    )
    if status_changed:
        # Named event per Section 2 Principle 6's own example ("Employee status changed")
        await event_bus.publish(
            db, "Employee.status_changed", resource_type="Employee", resource_id=employee.id,
            payload={"old_status": old_snapshot["status"], "new_status": employee.status},
        )
    else:
        await event_bus.publish(
            db, "Employee.updated", resource_type="Employee", resource_id=employee.id,
            payload={"old": old_snapshot, "new": model_to_dict(employee)},
        )

    await db.commit()
    await db.refresh(employee)

    return SingleResponse(data=EmployeeOut.model_validate(employee))


@router.delete("/{employee_id}", status_code=200, dependencies=[Depends(require_role("Admin"))])
async def delete_employee(
    employee_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete — transitions status to 'exited'. Admin only. Never hard-deletes."""
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    if employee.status == "exited":
        raise HTTPException(status_code=400, detail="Employee is already exited")

    old_snapshot = model_to_dict(employee)
    employee.status = "exited"
    await db.flush()

    await write_audit_log(
        db, user_id=current_user.id, resource_type="Employee", resource_id=employee.id,
        action="delete", old_value=old_snapshot, new_value=model_to_dict(employee),
    )
    await event_bus.publish(
        db, "Employee.exited", resource_type="Employee", resource_id=employee.id,
        payload=model_to_dict(employee),
    )

    await db.commit()

    return {"message": "Employee marked as exited", "id": str(employee_id)}
