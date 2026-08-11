# Nexus One — Starter Kit

This is the minimal Q1 stack from the Nexus One Architecture Plan:
**postgres + n8n + nexus-api (FastAPI) + nexus-ui (React)**, wired
together with Docker Compose. Everything here is a working skeleton —
health checks and DB connectivity work out of the box, and each
Foundation Core endpoint is stubbed with a `TODO` for you to implement.

## Prerequisites

- Docker + Docker Compose installed
- Git

## First-time setup

```bash
# 1. Copy the env template and fill in real values
cp .env.example .env

# 2. Build and start everything
docker-compose up --build
```

## Verify it's working

- API health check: http://localhost:8000/health
- API readiness (checks DB): http://localhost:8000/readiness
- API docs (Swagger): http://localhost:8000/docs
- Frontend: http://localhost:3000 (should show "Foundation Core API status: ok")
- n8n: http://localhost:5678 (login with N8N_USER / N8N_PASSWORD from .env)
- Postgres: localhost:5432 (user: nexus, db: nexus_core)

## Project structure

```
nexus-one/
├── docker-compose.yml       # the 4-container Q1 stack
├── .env.example             # copy to .env and fill in
├── api/                     # Foundation Core — FastAPI
│   ├── app/
│   │   ├── main.py          # app entrypoint, health/readiness
│   │   ├── core/
│   │   │   ├── config.py    # env-based settings
│   │   │   ├── database.py  # async SQLAlchemy session
│   │   │   └── sdk.py       # CoreSDK — client every future module uses
│   │   └── api/v1/          # auth, companies, employees, suppliers, assets, theme
│   ├── migrations/          # Alembic migrations go here (empty — next step)
│   └── Dockerfile
└── ui/                       # React frontend
    ├── src/
    │   ├── hooks/useTheme.js # shared theme hook (Section 8 of the plan)
    │   └── App.js
    └── Dockerfile
```

## What's implemented vs. stubbed

**Working:**
- Docker Compose networking between all 4 services
- FastAPI health (`/health`) and readiness (`/readiness`, checks DB) endpoints
- Async DB connection to Postgres
- Theme endpoint returns the default theme JSON from the plan
- React app fetches theme + API health and renders them

**Stubbed (TODO markers in code) — this is your next work:**
- Alembic migrations for Company / Employee / Supplier / Asset tables (nothing in the DB yet)
- Auth: login/refresh/logout (no JWT issuance yet)
- All Company/Employee/Supplier/Asset CRUD logic (routes exist, return empty data)
- RBAC enforcement
- Audit logging

## Recommended next steps (matches Phase 1 of the plan)

1. ~~Run the Alembic migrations~~ ✅ done
2. ~~JWT login~~ ✅ done — see "Testing auth" below
3. Wire up real CRUD in `companies.py` / `employees.py` / `suppliers.py` / `assets.py` against the DB
4. Add audit logging middleware
5. Add RBAC role checks as a dependency on protected routes (see `require_role()` in `app/core/security.py` — already usable)

## Running the Alembic migrations

With the stack already running (`docker-compose up`), open a **second** terminal and run:

```bash
docker-compose exec nexus-api alembic upgrade head
```

This creates a `foundation` schema in Postgres with tables: `company`, `employee`, `supplier`, `asset`, `user`, `revoked_token` — matching the fields specified in Section 3 of the architecture plan.

**Verify it worked:**
```bash
docker-compose exec postgres psql -U nexus -d nexus_core -c "\dt foundation.*"
```
You should see all 6 tables listed.

**To undo the migration** (e.g. to test rollback, per the plan's "all migrations reversible" requirement):
```bash
docker-compose exec nexus-api alembic downgrade -1
```

**To check migration history:**
```bash
docker-compose exec nexus-api alembic history
docker-compose exec nexus-api alembic current
```

## Testing auth (login / refresh / logout)

There's no public registration endpoint by design — Foundation Core user creation is meant to go through admin-only flows. For Phase 1, seed your first user directly:

```bash
docker-compose exec nexus-api python -m scripts.seed_admin
```

This creates `admin@casterly.com` / `admin123` (override via `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` env vars).

**Test it via Swagger** (`http://localhost:8000/docs`):
1. Expand `POST /api/v1/auth/login`, click "Try it out"
2. Body: `{"email": "admin@casterly.com", "password": "admin123"}`
3. Execute — you'll get back an `access_token` and `refresh_token`
4. Copy the `access_token`, click the **Authorize** button (top right of Swagger UI), paste it in
5. Try `GET /api/v1/auth/me` — should return your user's email/role

**Test it via curl:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@casterly.com","password":"admin123"}'
```


