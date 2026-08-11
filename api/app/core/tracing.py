"""
Distributed tracing (Phase 2, Section 9: "Distributed tracing
(correlation IDs)"). A single trace_id is generated per incoming request
(or taken from an X-Trace-ID header if the caller already has one — e.g.
a future API gateway or another service calling in) and made available
anywhere during that request via a contextvar, without needing to thread
it through every function signature.

Anything written during a request — log lines, audit rows, event rows —
can pull the current trace_id and tag itself with it, so a single request
can be followed end-to-end across logs/audit/events even though they're
three different tables/streams.
"""
import uuid
from contextvars import ContextVar

_trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")


def get_trace_id() -> str:
    """Returns the current request's trace ID, or "" if called outside a request."""
    return _trace_id_var.get()


def set_trace_id(trace_id: str) -> None:
    _trace_id_var.set(trace_id)


def new_trace_id() -> str:
    return uuid.uuid4().hex
