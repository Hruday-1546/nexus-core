"""
Audit logging helper (Section 3.8). Every module's create/update/delete
routes call write_audit_log() so there's exactly one code path that
produces audit rows — no route hand-rolls its own logging.

PII masking (Section 3.8: "PII marking in audit", "Sensitive data masking
in logs"): password_hash and similar secret fields are stripped before a
snapshot is serialized, never written to old_value/new_value.
"""
import json
import uuid
from datetime import datetime
from typing import Optional, Any

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.core.tracing import get_trace_id

# Fields that must never be written into an audit snapshot, regardless of
# which resource type they belong to.
_SENSITIVE_FIELDS = {"password_hash", "password", "token", "access_token", "refresh_token"}


def model_to_dict(obj: Any) -> dict:
    """Converts a SQLAlchemy model instance to a plain dict of column values."""
    return {c.key: getattr(obj, c.key) for c in inspect(obj).mapper.column_attrs}


def _default_json(value: Any) -> Any:
    """Handles types json.dumps can't serialize natively (UUID, datetime, Decimal)."""
    if isinstance(value, (uuid.UUID,)):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _snapshot(obj: Optional[dict]) -> Optional[str]:
    """Serializes a dict to JSON for storage, masking sensitive fields first."""
    if obj is None:
        return None
    cleaned = {k: v for k, v in obj.items() if k not in _SENSITIVE_FIELDS}
    return json.dumps(cleaned, default=_default_json)


async def write_audit_log(
    db: AsyncSession,
    *,
    user_id: Optional[uuid.UUID],
    resource_type: str,
    resource_id: Optional[str] = None,
    action: str,
    old_value: Optional[dict] = None,
    new_value: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> None:
    """
    Writes one audit row. Does NOT commit — callers already commit the
    main change in the same request, and the audit row rides along in
    that same transaction so the two can never disagree.
    """
    entry = AuditLog(
        id=uuid.uuid4(),
        user_id=user_id,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        action=action,
        old_value=_snapshot(old_value),
        new_value=_snapshot(new_value),
        ip_address=ip_address,
        trace_id=get_trace_id() or None,
    )
    db.add(entry)
