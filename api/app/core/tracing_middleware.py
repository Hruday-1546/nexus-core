"""
Request middleware tying tracing + structured logging together:
1. Extract/generate a trace_id for this request, store it in the contextvar
2. Time the request
3. Log one structured JSON line when it completes (method, path, status, duration)
4. Echo the trace_id back in the response header, so a client (or another
   service, later) can correlate their own logs with this request too
"""
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.tracing import get_trace_id, set_trace_id, new_trace_id
from app.core.logging_config import app_logger


class TracingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("X-Trace-ID") or new_trace_id()
        set_trace_id(trace_id)

        start = time.monotonic()
        response = await call_next(request)
        duration_ms = round((time.monotonic() - start) * 1000, 2)

        response.headers["X-Trace-ID"] = trace_id

        app_logger.info(
            "request completed",
            extra={"context": {
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else None,
            }},
        )

        return response
