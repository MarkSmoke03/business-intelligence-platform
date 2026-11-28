# Architecture

```
Browser ──► Next.js (frontend, :3000) ──► FastAPI (backend, :8000) ──► PostgreSQL (:5432)
             server components fetch        routers → services → SQL
             /api/backend/* rewrite ──────►  (browser uploads go via the rewrite)
```

## Data pipeline

The product promise is *raw data → ingestion → validation → transformation → storage →
analysis → visualisation → insights*. Where each stage lives today:

| Stage | Where | Status |
|---|---|---|
| Raw data | Demo simulation (`app/seed/simulation.py`) or uploaded CSV | ✅ |
| Ingestion | `data_processing/readers.py` — CSV & Excel, structural checks | ✅ |
| Validation | `data_processing/validation.py` driven by declarative `targets.py` | ✅ |
| Transformation & storage | `services/import_processing.py` — dry-run plan, duplicate handling, one-transaction write | ✅ expenses, customers, products |
| Analysis | `services/analytics/queries.py` (SQL aggregates) + `domain/` (pure maths) | ✅ |
| Visualisation | `frontend/features/*` | ✅ Overview, Sales, Finance, Inventory, Customers, Reports |
| Insights | KPI context lines and alerts generated from data | ✅ rule-based; AI later |

## Backend layers

| Layer | Responsibility | Must not |
|---|---|---|
| `api/` | HTTP: parse & validate input, call a service, return a schema | contain business rules or SQL |
| `services/` | Business use-cases; build responses from queries + domain functions | know about HTTP |
| `services/analytics/queries.py` | One function per business question, executed in SQL | format output |
| `domain/` | Pure calculations (periods, % change, ageing, stock status) | do I/O — so it is trivially unit-tested |
| `data_processing/` | File parsing, profiling, validation/coercion | touch the database |
| `models/`, `schemas/` | Database tables / API contracts | — |

**Why no repository layer?** Analytics here are aggregate queries, not CRUD on single
entities. A repository class per table would add indirection without adding testability
(services are integration-tested against a real database; maths is unit-tested). This can
be revisited when CRUD features arrive.

**Sync SQLAlchemy.** FastAPI runs sync endpoints in a thread pool, so blocking DB calls do
not block the event loop. Async SQLAlchemy would add complexity without a measurable gain
at this scale.

**Errors.** Every error response is `{"error": {"code", "message", "details?"}}`. Database
outages map to `503 database_unavailable`; unexpected exceptions are logged with a stack
trace and returned as a generic `500` (no internals leaked). Every response carries an
`x-request-id` that also appears in the request log line.

## Frontend structure

| Folder | Contents |
|---|---|
| `app/` | Routes. `(app)/layout.tsx` is the shell (sidebar, header) and loads the signed-in user; `login/` is the sign-in page. |
| `proxy.ts` | Redirects visitors without a session cookie to `/login`. |
| `components/ui/` | shadcn-style primitives (Radix + Tailwind), owned source code |
| `components/layout/`, `components/charts/` | Shell pieces; shared chart legend/tooltip/table view |
| `features/<feature>/` | Feature-specific components and API calls (dashboard, imports) |
| `lib/` | API clients, formatting, period parsing, utilities |
| `types/api.ts` | TypeScript mirror of the API schemas |

- **Server components fetch data** (`lib/api/server.ts`), so API calls and the API URL stay
  on the server. Interactive pieces (charts, selectors, the import wizard) are client components.
- **State lives in the URL** (`?period=90d&granularity=weekly&page=2`): views are shareable
  and survive reloads; the server re-renders with the new parameters.
- **Each dashboard panel loads independently** inside its own `<Suspense>` and catches its
  own errors, so one failing endpoint shows an inline error instead of a blank page.
- **The browser talks to one origin.** Client-side calls (uploads) go to `/api/backend/*`,
  which Next.js rewrites to FastAPI — no CORS in the browser, API URL not in client bundles.

## Design system

Tokens are CSS variables in `frontend/app/globals.css` (surfaces, text, borders, status,
chart colours). Chart colours were checked with a colour-vision-deficiency validator;
status colours (good/warning/critical) are reserved for status and always paired with an
icon and label. Every chart has a "View data table" alternative.

## Authentication and access control

```
Browser ──(httpOnly cookie ll_session)──► Next.js server ──(Authorization: Bearer)──► FastAPI
Browser ──(cookie, same origin /api/backend/*)──────────────────────────────────────► FastAPI
```

- **Sign-in** (`POST /api/v1/auth/login`) is called by a Next.js *server action*; the returned
  token is stored in an `httpOnly`, `SameSite=Lax` cookie. Browser JavaScript never sees it.
- **Sessions are server-side** (`user_sessions`). Only the token's SHA-256 hash is stored, so
  sign-out and password changes can revoke sessions immediately — unlike a self-contained JWT.
- **Every request is resolved to a user** in `api/deps.py` (`get_auth`). Business-scoped routes
  then require the URL's business to be the user's own; anything else is a 404.
- **Roles**: owner (everything, incl. business settings) → manager / analyst (also import data)
  → viewer (read-only). Enforced in the API (`Writer`, `Admin` dependencies); the UI only hides
  what the API would refuse anyway.
- **Frontend gate**: `proxy.ts` redirects requests without a session cookie to `/login`. Real
  validation is the API's job: an expired or revoked session gets a 401, and the app layout
  redirects to `/login?expired=1`.
- **Hardening**: scrypt password hashes; per-email login throttling (in memory — use Redis with
  several API processes); one error message for every sign-in failure; timing-equalised checks
  for unknown emails; open-redirect protection on `?next=`; CSV-injection protection in reports.

## Testing and CI

| Suite | What it covers |
|---|---|
| `backend/tests/unit` | Pure calculations, parsing, validation, simulation invariants, password hashing |
| `backend/tests/integration` | Every endpoint against PostgreSQL, using small hand-computed datasets; auth, roles and tenant isolation |
| `frontend/tests` | Formatting, URL parsing, safe redirects, upload pre-checks (Vitest) |
| `.github/workflows/ci.yml` | Runs all of the above, plus lint, `alembic check`, typecheck and a production build, on every push |
