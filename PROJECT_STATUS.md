# Project status

_Last updated: 28 November 2026 — all six planned phases complete, plus authentication._

## Summary

| Phase | Scope | Status |
|---|---|---|
| 1 — Foundation | Monorepo, Docker Compose (PostgreSQL), FastAPI, Next.js, env config, health check, logging, error handling | ✅ |
| 2 — Dashboard | App shell, KPI cards, charts, tables, loading/error/empty states | ✅ |
| 3 — Data layer | Schema + migrations, deterministic demo simulation, analytics services, API | ✅ |
| 4 — Data imports | CSV + Excel; upload → preview → validate → map → confirm → process → review | ✅ |
| Auth | Sign-in, server-side sessions, roles, tenant isolation, settings, password change | ✅ |
| 5 — Analytics | Sales, Finance, Inventory, Customers (+ customer profiles) | ✅ |
| 6 — Quality | Reports, frontend tests, CI, documentation, browser verification | ✅ |

Tests: **190 backend** (unit + integration against PostgreSQL) and **15 frontend**, all passing.

## Completed — by phase

### Phase 1 — Foundation
- [x] `docker-compose.yml` (PostgreSQL 16, health check, init script creating `ledgerlens_test`)
- [x] FastAPI: config, request logging with IDs, error envelope, 503 on database outage, `/health`, OpenAPI docs
- [x] Next.js app talking to the API (server-side fetches; `/api/backend` rewrite for the browser)
- [x] `Makefile`, env templates, README

### Phase 2 — Dashboard
- [x] Sidebar, mobile drawer, header (business, period, alerts, user menu)
- [x] Overview: 6 KPIs, revenue trend, expenses, top products, orders, receivables ageing, inventory, transactions
- [x] Per-panel loading skeletons, error and empty states; data-table view for every chart

### Phase 3 — Data layer
- [x] 16 business tables (migration 0001) with constraints, indexes and deletion policies
- [x] Deterministic two-year simulation (~50k rows) and `python -m app.seed`
- [x] Analytics queries and pure domain calculations; hand-computed integration tests

### Phase 4 — Data imports
- [x] CSV and Excel readers sharing structural checks; column profiling
- [x] Declarative targets (expenses, customers, products); validation = transformation (`coerce_value`)
- [x] Dry-run plan; one-transaction processing with row lock; duplicate policies; lineage; audit trail
- [x] Migration 0002

### Authentication
- [x] scrypt password hashes; server-side sessions storing token hashes (migration 0003)
- [x] Login / logout / me / change-password; per-email throttling; uniform error message
- [x] All business endpoints require a session; users see only their own business; viewers read-only; owner-only settings
- [x] Sign-in page, `httpOnly` `SameSite=Lax` cookie, `proxy.ts` gate, safe `?next=` redirects
- [x] Settings: owner edits business profile; everyone changes their password

### Phase 5 — Analytics pages
- [x] Supplier payments (`purchase_orders.paid_date`, migration 0004), generated from a separate random stream so existing demo data is unchanged
- [x] Sales: breakdowns, top customers, delivery performance, product table, filtered transactions
- [x] Finance: monthly P&L, cash flow, DSO, payables, expenses by month
- [x] Inventory: stock per SKU, slow movers, purchase orders, supplier performance
- [x] Customers: list (balances, credit use, days to pay) and profile pages

### Phase 6 — Quality
- [x] Reports page with seven CSV exports (UTF-8 BOM, numeric cells, CSV-injection protection)
- [x] Vitest frontend tests; `make test` runs both suites
- [x] GitHub Actions CI: lint, `alembic check`, backend tests on PostgreSQL, typecheck, frontend tests, build
- [x] Every page verified in a real browser at desktop and phone widths (no console errors, no overflow)
- [x] `START_HERE.txt`; architecture, database, metrics and imports docs

## Decisions log

| Decision | Reason |
|---|---|
| PostgreSQL in Docker; API and web run natively | Fast reloads while developing |
| No repository layer (api → services → SQL; pure maths in `domain/`) | Analytics are aggregates; the extra layer would add indirection without testability |
| Synchronous SQLAlchemy | Simpler; FastAPI runs sync endpoints in a thread pool |
| Money: `NUMERIC(14,2)` → `Decimal` → JSON string | Exactness |
| Net profit = revenue − COGS − operating expenses; stock purchases are not expenses | Avoids double counting |
| Payment status, overdue, stock movement, past stock, payables and days-to-pay are derived | Stored copies drift |
| Demo data from a seeded simulation anchored to today | Realistic, internally consistent, reproducible |
| shadcn-style components written by hand | Registry unreachable from the build sandbox; same owned-source result |
| URL holds page state; panels load independently in Suspense | Shareable views; isolated failures |
| Server-side sessions (hashed tokens) instead of JWTs | Real logout and revocation; nothing secret in the database |
| scrypt from the standard library for passwords | Memory-hard, well-reviewed, no extra dependency |
| Login throttling in memory | Adequate for one API process; Redis needed when scaling out |
| Other tenants' resources return 404, not 403 | Doesn't confirm that another business's IDs exist |
| Cash flow assumes expenses are paid when incurred | There is no separate expense-payment record |
| Supplier payment dates from a separate random stream | Adding them did not change any previously generated numbers |
| CSV reports, not PDF | Spreadsheet-friendly and dependency-free; PDF can be added later |
| Docker database on host port 5433 | A PostgreSQL installed directly on Windows also listens on localhost:5432 without Docker reporting a conflict; the API then reached the wrong server (found during first Windows setup) |
| Database errors are classified (login rejected / not migrated / unreachable) | A generic "unavailable" hid the real cause; the message now names it and the fix |

## Known issues & limitations

- **Docker not verified in the build sandbox.** `docker-compose.yml` was validated with `docker compose config`; everything else was tested against a native PostgreSQL 16 with identical settings. CI runs PostgreSQL as a service.
- **Demo credentials** are shared and shown on the sign-in page when `SHOW_DEMO_CREDENTIALS=true`. For any real deployment: turn that off, re-seed or create real users, set `SESSION_COOKIE_SECURE=true` and serve over HTTPS.
- **No user management UI yet** — users are created by the seed (or directly in the database). No password-reset email.
- **Login throttling is per API process** (in memory).
- **Completed imports cannot be reverted**; only expenses, customers and products can be imported; Excel reads the first sheet only.
- **VAT is not modelled**; inventory is valued at current unit cost (not FIFO/average); no bad-debt write-off.
- **API types are maintained by hand** in `frontend/types/api.ts` (generate from OpenAPI to prevent drift).
- **Light theme only.** Dark mode needs its own validated chart palette.
- **Demo data ages** — re-run `make seed` to move the history to today.

## Possible next steps

1. **AI insights** — monthly narrative summaries generated by a language model from the computed metrics (requires an API key and has a per-use cost).
2. **Team management** — invite users, change roles, deactivate accounts, password reset by email.
3. **Import follow-ups** — revert an import; choose an Excel sheet; import sales, invoices and payments.
4. **Deployment** — HTTPS hosting, managed PostgreSQL, Redis for throttling, scheduled backups.
5. **Polish** — dark mode, PDF reports, OpenAPI-generated frontend types, Playwright tests in CI.
