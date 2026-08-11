"""
Event emission infrastructure (Phase 2, Section 9 of the plan:
"Event emission infrastructure (Company.created, Asset.created, etc.)").

Modules should never call n8n directly. Instead they call
EventBus.publish(...), which:
1. Always durably records the event first (status="pending")
2. Then makes a best-effort attempt to deliver it to n8n via webhook
3. Never raises on delivery failure — a down or not-yet-configured n8n
   must never break the API request that triggered the event

This mirrors the Core SDK's module-integration pattern from Section 7:
    await self.events.publish("WorkOrderCreated", {...})
"""
import json
import uuid
from datetime import datetime
from typing import Any, Optional

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.tracing import get_trace_id
from app.models import Event

# Same masking discipline as the audit log — event payloads must never
# carry secrets either.
_SENSITIVE_FIELDS = {"password_hash", "password", "token", "access_token", "refresh_token"}


def _default_json(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _clean_payload(payload: dict) -> dict:
    return {k: v for k, v in payload.items() if k not in _SENSITIVE_FIELDS}


class EventBus:
    def __init__(self, webhook_base_url: str = settings.N8N_WEBHOOK_BASE_URL, timeout: float = 2.0):
        self.webhook_base_url = webhook_base_url.rstrip("/") if webhook_base_url else ""
        self.timeout = timeout

    async def publish(
        self,
        db: AsyncSession,
        event_type: str,
        *,
        resource_type: str,
        resource_id: Optional[str] = None,
        payload: Optional[dict] = None,
    ) -> Event:
        """
        Records the event (in the same transaction as whatever change
        triggered it — caller commits) and attempts best-effort delivery
        to n8n. Returns the Event row either way.
        """
        cleaned = _clean_payload(payload or {})
        serialized_payload = json.dumps(cleaned, default=_default_json)
        current_trace_id = get_trace_id() or None
        event = Event(
            id=uuid.uuid4(),
            event_type=event_type,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id is not None else None,
            payload=serialized_payload,
            status="pending",
            trace_id=current_trace_id,
        )
        db.add(event)
        await db.flush()  # so event.id / created_at are populated for the delivery attempt

        if self.webhook_base_url:
            try:
                # Build the full body ourselves and send pre-serialized JSON bytes
                # via `content=`, not `json=` — httpx's own encoder for `json=`
                # doesn't know about our _default_json handler and chokes on
                # UUID/datetime values that are still live Python objects here.
                body = json.dumps({
                    "event_type": event_type,
                    "resource_type": resource_type,
                    "resource_id": event.resource_id,
                    "trace_id": current_trace_id,
                    "payload": cleaned,
                }, default=_default_json)

                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(
                        f"{self.webhook_base_url}/webhook/{event_type}",
                        content=body,
                        headers={"Content-Type": "application/json", "X-Trace-ID": current_trace_id or ""},
                    )
                if resp.status_code < 300:
                    event.status = "delivered"
                    event.delivered_at = datetime.utcnow()
                else:
                    event.status = "failed"
                    event.delivery_error = f"HTTP {resp.status_code}"
            except Exception as exc:
                # Never let a webhook problem break the request that triggered it.
                event.status = "failed"
                event.delivery_error = str(exc)[:500]
        # else: no webhook configured yet — event stays "pending" by design,
        # ready to be delivered later once n8n workflows are wired up.

        return event


event_bus = EventBus()
