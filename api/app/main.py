"""
Nexus One — Foundation Core API
Entry point for the FastAPI application.

Foundation Core is the protected, immutable layer every module depends on.
All access to Company / Employee / Supplier / Asset data goes through
these versioned REST APIs — never direct DB access from other modules.
"""
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import engine, get_db
from app.core.config import settings
from app.core.logging_config import setup_logging
from app.core.tracing_middleware import TracingMiddleware
from app.api.v1 import companies, employees, suppliers, assets, auth, theme, audit, events

# Structured JSON logging (Section 9: "Structured logging (JSON with context)").
# Set up before the app starts handling anything, so every log line from here
# on — including uvicorn's own — comes out as JSON.
setup_logging()

app = FastAPI(
    title="Nexus One — Foundation Core API",
    version="v1",
    description="Protected Foundation Core exposing Company, Employee, Supplier, Asset, Auth, Theme via REST.",
)

# Allow the React dev server (and any other frontend origins) to call this API.
# TODO: in staging/production, restrict allow_origins to the real frontend domain(s).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Distributed tracing (Section 9: "Distributed tracing (correlation IDs)").
# Added LAST — Starlette wraps middleware such that the most recently added
# one becomes the OUTERMOST layer, running first on the way in and last on
# the way out. That's what we want here: a trace_id must exist before CORS
# or anything else touches the request, so every log line/audit row/event
# row produced during it can be tagged with the same ID.
app.add_middleware(TracingMiddleware)

# --- Foundation Core routers (all versioned under /api/v1) ---
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(companies.router, prefix="/api/v1/companies", tags=["companies"])
app.include_router(employees.router, prefix="/api/v1/employees", tags=["employees"])
app.include_router(suppliers.router, prefix="/api/v1/suppliers", tags=["suppliers"])
app.include_router(assets.router, prefix="/api/v1/assets", tags=["assets"])
app.include_router(theme.router, prefix="/api/v1/theme", tags=["theme"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["audit"])
app.include_router(events.router, prefix="/api/v1/events", tags=["events"])


@app.get("/health", tags=["system"])
async def health():
    """Liveness check — is the process up."""
    return {"status": "ok"}


@app.get("/readiness", tags=["system"])
async def readiness(db: AsyncSession = Depends(get_db)):
    """Readiness check — are dependencies (DB) reachable."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return {"status": "not_ready", "database": "unreachable", "error": str(e)}


@app.get("/", tags=["system"])
async def root():
    return {"service": "nexus-core-api", "environment": settings.ENVIRONMENT}
