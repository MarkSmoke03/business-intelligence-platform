# Project status

_Last updated: 27 November 2026 — end of the first build session (Phases 1–3, plus the
first part of Phases 4–6)._

## Summary

| Phase | Scope | Status |
|---|---|---|
| 1 — Foundation | Monorepo, Docker Compose (PostgreSQL), FastAPI, Next.js, env config, health check, logging, error handling | ✅ Done |
| 2 — Dashboard | App shell (sidebar, header, selectors), KPI cards, charts, tables | ✅ Overview done; other sections are "planned" pages |
| 3 — Data layer | 16-entity schema + migration, deterministic demo simulation, analytics services, API endpoints | ✅ Done |
| 4 — Data imports | Upload, preview, validate, map, confirm | 🟡 Up to row validation; **processing not started** |
| 5 — Analytics | Dashboard on real DB calculations | ✅ Overview; Sales/Finance/Inventory/Customers pages pending |
| 6 — Quality | Tests, error handling, responsive design, docs | 🟡 Strong start (115 backend tests); no frontend tests yet |

## Completed

### Infrastructure
- [x] `docker-compose.yml` (PostgreSQL 16, health check, init script creating `ledgerlens_test`)
- [x] Environment configuration (`backend/.env`, `frontend/.env.local`, root `.env` for Compose)
- [x] `Makefile` for setup / run / test / lint
- [x] README with run instructions

### Backend
- [x] FastAPI app: CORS, request logging with request IDs, consistent error envelope, 503 on DB outage
- [x] `GET /api/v1/health` reports DB status, latency and migration revision
- [x] SQLAlchemy models for all 16 entities; Alembic migration `0001`
- [x] Deterministic demo simulation (≈6.5k sales, 24k sale lines, 6.4k invoices, 6.1k payments, 5.5k deliveries, 600 POs, 870 expenses) and `python -m app.seed`
- [x] Dashboard endpoints: KPIs, revenue trend, expenses, top products, receivables, inventory, transactions, alerts
- [x] Import endpoints: upload, list, detail, validate, delete, import targets
- [x] CSV reader (encoding & delimiter detection, duplicate/blank headers, ragged rows), column type inference, declarative target schemas, row validation

### Frontend
- [x] Shell: sidebar, mobile navigation drawer, header with page title, business selector, period selector, alerts, user menu
- [x] Overview: 6 KPI cards, revenue chart (daily/weekly/monthly + previous period), expenses, top products, order volume, receivables ageing, inventory health & stock movement, transactions with pagination
- [x] Loading skeletons, per-panel error states, empty states, "API unreachable" screen
- [x] Data Imports: 7-step workflow, drag & drop, file details, column profiles, preview, mapping, validation results, history, delete
- [x] Settings (read-only business profile from the API); honest "planned" pages for Sales, Finance, Inventory, Customers, Reports

### Testing (backend: 115 tests, all passing)
- [x] Unit: % change, sentiment, profit, money rounding, ageing boundaries, stock status, inventory reconstruction, periods, bucketing, receivables summary, parsers, CSV reader, inference, validation, mapping suggestions, simulation invariants
- [x] Integration (real PostgreSQL): every dashboard endpoint against a hand-computed dataset; health; imports flow; error envelopes
- [x] Sample invalid datasets in `backend/tests/fixtures/`

## Next steps (proposed order)

1. **Phase 4 — import processing.** Transform validated rows and write them in one transaction; link created records to `data_imports` (the `expenses.data_import_id` column already exists); detect duplicates against existing records (e.g. existing customer codes / SKUs → update vs skip); show a results summary. Then add Excel (`.xlsx`) via a new reader.
2. **Section pages** — Sales, Finance (P&L by month, payables, cash flow from payments), Inventory (per-SKU detail, open POs), Customers (list + profile).
3. **Authentication & roles** — replace the demo session; scope every request to the user's business.
4. **Frontend tests** — component tests for formatting and status logic; one Playwright smoke test of the dashboard and import flow.
5. **Reports & export** — CSV/PDF summaries.
6. **AI insights** (later phase) — natural-language summaries grounded in the computed metrics.

## Decisions log

| Decision | Reason |
|---|---|
| PostgreSQL in Docker; API and web run natively | Fast reloads while developing; the spec asked for Compose for PostgreSQL |
| No repository layer (api → services → SQL) | Analytics are aggregate queries; a per-table repository would be indirection without benefit |
| Synchronous SQLAlchemy | Simpler; FastAPI runs sync endpoints in a thread pool |
| Money: `NUMERIC(14,2)` → `Decimal` → JSON string | Exactness; the frontend converts to numbers only for display |
| Net profit = revenue − COGS − operating expenses; inventory purchases are not expenses | Avoids double counting; "Procurement" = procurement overheads |
| COGS from `sale_items.unit_cost` snapshot | History stays correct when costs change |
| Payment status, overdue, stock movement and past stock are derived, not stored | Stored copies drift |
| Ageing buckets by invoice date; overdue by due date | Common SME convention; both shown |
| Enums as VARCHAR + CHECK | Easier to evolve than native PG enums |
| Demo data from a seeded simulation, anchored to today | Realistic, internally consistent scenarios; reproducible with `--anchor-date` |
| shadcn-style components written by hand | The shadcn registry was unreachable from the build environment; the output is the same kind of owned source code. `components.json` is included so `npx shadcn add` works later. |
| URL holds dashboard state; each panel fetched separately in Suspense | Shareable views; independent loading and failure |
| Browser → `/api/backend/*` rewrite → FastAPI | Single origin, no browser CORS, API URL kept server-side |
| Import parsing with Python `csv` rather than `pandas.read_csv` | pandas silently "repairs" duplicate headers and ragged rows (it shifted data into an index column during testing); we must report these instead |

## Known issues & limitations

- **Docker not verified in the build environment.** The Docker daemon could not run in the sandbox used to build this, so `docker-compose.yml` was validated with `docker compose config` and everything else was tested against a native PostgreSQL 16 with identical credentials. First `make db-up` on your machine is the real test.
- **No authentication.** The user menu shows the business owner as a fixed "demo" user; anyone with network access to the API can read all data. Don't deploy publicly as-is.
- **Import processing is not implemented** — imports stop after validation (clearly shown in the UI).
- **Demo data ages.** History ends on the day you run `make seed`; re-seed to refresh.
- **VAT is not modelled** — revenue is treated as net amounts.
- **Inventory valuation uses current unit cost** (not FIFO/weighted average). Historical stock reconstruction assumes receipts and sales are the only stock movements (no adjustments/write-offs yet).
- **No bad-debt write-off** — very old unpaid invoices stay in receivables (the 90+ bucket shows K ~485k).
- **API types are maintained by hand** in `frontend/types/api.ts`; generate them from OpenAPI to prevent drift.
- **Light theme only.** Dark mode needs its own validated chart palette.
- **Transactions pagination uses OFFSET** — fine at this scale; keyset pagination for large datasets.
- **Customer/import time zone.** Dates are business-local (`Africa/Lusaka`); multi-time-zone businesses are not considered.
- On small screens the business selector lives only in the navigation drawer (name shown, switching not available).
- ESLint is pinned to 9.x (flagged as no longer supported) because `eslint-config-next`'s plugins have not been verified with ESLint 10.
