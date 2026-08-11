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
2. ~~JWT login~~ ✅ done
3. ~~Real Company CRUD~~ ✅ done
4. ~~Real Employee CRUD~~ ✅ done
5. ~~Real Supplier CRUD~~ ✅ done
6. ~~Real Asset CRUD~~ ✅ done
7. ~~Audit logging~~ ✅ done — see "Testing Audit Logging" below

**All 8 Phase 1 deliverables from Section 9 of the plan are now implemented.** Next milestone: CTO/Architecture team sign-off, then Phase 2 (event emission, n8n integration, multi-tenant context).

## Testing Audit Logging

Every create/update/delete on Company/Employee/Supplier/Asset — plus login success/failure and RBAC denials — writes a row to `foundation.audit_log` in the same transaction as the change itself.

**View the trail** — `GET /api/v1/audit` (Admin only):
```
GET /api/v1/audit?resource_type=Company&action=update
GET /api/v1/audit?user_id=<a user id>
GET /api/v1/audit?start_date=2026-08-01T00:00:00
```
Returns newest-first, paginated `{data, meta}`, same envelope as everything else.

**What gets logged automatically, no extra code needed per-route:**
- Every Company/Employee/Supplier/Asset create → `old_value: null`, `new_value: {...}`
- Every update → both `old_value` and `new_value` snapshots, so you can see exactly what changed
- Every soft delete → the state right before deactivation/suspension/exit
- Every login attempt — `login_success` or `login_failure` (failed attempts log the attempted email, not which account, to avoid confirming valid emails to an attacker)
- Every `403` from an RBAC check (e.g., a non-Admin trying to delete something) → `access_denied`, with which role was required vs. what the user actually had

**PII safety**: `password_hash` and similar secret fields are stripped before anything is written to `old_value`/`new_value` — verified directly, not just assumed.

**Immutability**: no route in the codebase issues an UPDATE or DELETE against `audit_log` — it's insert-only by construction.




## Testing Employee CRUD

Requires a valid access token and an existing, active company (create one via Company CRUD first).

**Create** — `POST /api/v1/employees`:
```json
{"company_id": "<a real company id>", "name": "Jane Doe", "email": "jane@acme.com", "role": "Operator"}
```
New employees always start at `status: "onboarded"`. Returns `409` if that email already exists within that company (email uniqueness is per-company, not global). Returns `404` if the company doesn't exist or is inactive.

**Update status** — `PUT /api/v1/employees/{id}` with `{"status": "active"}`. Only valid transitions are allowed:
`onboarded → active or exited`, `active → on_leave or exited`, `on_leave → active or exited`, `exited` is terminal (nothing allowed out). An invalid jump (e.g. `onboarded → on_leave` directly) returns `400`.

**Delete (soft)** — `DELETE /api/v1/employees/{id}`: requires `Admin` role, sets `status` to `exited`. Calling it twice returns `400` ("already exited").


## Testing Company CRUD

All endpoints require a valid access token (see "Testing auth" above to get one). In Swagger, click **Authorize** and paste your `access_token` first.

**Create a company** — `POST /api/v1/companies`:
```json
{"name": "Acme Refurb Co", "company_type": "external", "contact_email": "ops@acme.com"}
```
Returns `201` with the created company, including a generated `id`.

**List companies** — `GET /api/v1/companies`:
Returns `{"data": [...], "meta": {"total": N, "limit": 20, "offset": 0}}`. Try `?is_active=true` to filter.

**Get one** — `GET /api/v1/companies/{id}`: use the `id` from the create response.

**Update** — `PUT /api/v1/companies/{id}`: send only the fields you want to change, e.g. `{"contact_email": "new@acme.com"}`.

**Delete (soft)** — `DELETE /api/v1/companies/{id}`: requires the `Admin` role (your seeded admin user has this). This sets `is_active=False` — the row is never actually removed, matching the plan's "soft delete" pattern used everywhere in Foundation Core.

**Duplicate name check**: creating a second company with the same name (case-insensitive) while the first is still active returns `409 Conflict`.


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


## Phase 2: Event Emission Infrastructure

**Status: in progress.** First Phase 2 deliverable per Section 9 ("Event emission infrastructure (Company.created, Asset.created, etc.)") is now implemented.

### How it works

Every Company/Employee/Supplier/Asset create/update/delete now also emits an event via `EventBus` (`api/app/core/events.py`):
1. The event is **always durably recorded first** to `foundation.event`, in the same transaction as the change itself
2. Then a **best-effort** delivery attempt is made to n8n via webhook — if n8n has no listener configured, the event just sits as `status: "pending"`; it is never lost, and the original API request is never affected by delivery failure

### Configuring n8n delivery (optional for now)

Add to `.env`:
```
N8N_WEBHOOK_BASE_URL=http://n8n:5678
```
Then create a Webhook-triggered workflow in n8n's UI at a path matching the event name, e.g. `http://n8n:5678/webhook/Company.created`. Until you do this, events stay `pending` — that's expected, not an error.

### Events currently emitted

| Entity | Events |
|---|---|
| Company | `Company.created`, `Company.updated`, `Company.deactivated` |
| Employee | `Employee.created`, `Employee.updated`, `Employee.status_changed`, `Employee.exited` |
| Supplier | `Supplier.created`, `Supplier.updated`, `Supplier.status_changed`, `Supplier.suspended` |
| Asset | `Asset.created`, `Asset.updated`, `Asset.status_changed`, `Asset.certified`, `Asset.decommissioned` |

`Asset.certified` is named to match the domain event referenced in Section 3's Phase 3 example (`AssetQCCompleted` → certification workflow) — this is the hook n8n's future certification workflow will listen on.

### Inspecting the event log

`GET /api/v1/events` (Admin only) — filterable by `event_type`, `resource_id`, `status`. Useful while wiring up n8n workflows: a `pending` or `failed` status tells you exactly where to look.

### Next Phase 2 items (not yet built)

- n8n workflow engine actually consuming these events (currently n8n is running but has no workflows configured)
- Multi-tenant context propagation in tokens
- Asset Digital Twin facet architecture
- Distributed tracing / structured logging

## Phase 2: Structured Logging & Distributed Tracing

**Status: complete.** Per Section 9: "Distributed tracing (correlation IDs)" and "Structured logging (JSON with context)".

### How it works

- **Every request** gets a `trace_id` — either generated fresh, or taken from an incoming `X-Trace-ID` header if the caller already has one (e.g. a future gateway or service-to-service call)
- The `trace_id` is echoed back in the response as an `X-Trace-ID` header
- **Every log line** is a single JSON object (`timestamp`, `level`, `logger`, `message`, `trace_id`, `context`) — grep/jq-able, ready to ship to a log aggregator later
- **Audit rows and event rows both now carry the same `trace_id`** as the request that produced them — so one API call, its audit trail entry, and the event it fired can all be tied together by searching for one ID

### Verifying it

```bash
curl -i http://localhost:8000/health
```
Look for an `x-trace-id` response header. Then check your `docker-compose up` logs — you'll see a JSON line like:
```json
{"timestamp": "...", "level": "INFO", "logger": "nexus", "message": "request completed", "trace_id": "...", "context": {"method": "GET", "path": "/health", "status_code": 200, "duration_ms": 0.8}}
```

Create something (e.g. a Company) with a known trace_id, then check that both `GET /api/v1/audit` and `GET /api/v1/events` show the same `trace_id` on the resulting rows.

### Phase 2 status

All items from Section 9 are now complete except:
- Multi-tenant context propagation in tokens
- Asset Digital Twin facet architecture
- API gateway routing (Nginx) — explicitly a later/Q2+ item per the plan's own roadmap

## Phase 2: Multi-Tenant Context in Tokens

**Status: complete (propagation only — enforcement is deliberately NOT built yet).**

Per Section 9 ("Multi-tenant context propagation in tokens") and Critical Success Factor #6 ("Casterly is single-tenant; Command Center is multi-tenant... Add company_id scoping now, even if not enforced").

### What this is (and isn't)

- `User` now has a `company_id` column — which tenant (Company) the user belongs to
- Every access token now carries a `company_id` claim, verified directly: a user with no company gets `null`, a user with one gets the real UUID
- `GET /api/v1/auth/me` exposes it so you can see it on your own token

**This does NOT restrict access yet.** No query anywhere filters by the token's `company_id` — that's intentional. The plan explicitly schedules real tenant isolation for Command Center's Q4 rollout; this is the groundwork so that switch-on later doesn't require re-touching the auth layer.

### Testing it

Your existing seeded admin has no `company_id` (created before this existed), so their token's claim is `null` — check via `GET /api/v1/auth/me`. To see a real value, you'd link a user to a company (no dedicated endpoint yet — same one-off-script pattern as `seed_admin.py`) and confirm their token carries it.
