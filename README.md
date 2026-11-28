# LedgerLens

**Business Operations Intelligence Platform** — turns fragmented operational data
(sales, invoices, payments, stock, expenses) into business metrics and insights for
small and medium-sized businesses.

> Independent portfolio project. Not affiliated with any company. The demo business,
> *Kafue Valley Distributors Ltd*, and all of its customers and suppliers are fictional.

Every figure on the dashboard is **calculated by the API from database records** — nothing
is hard-coded. The demo data itself is produced by a deterministic *simulation* of two years
of trading (orders consuming stock, purchase orders with supplier lead times, customers
paying according to their payment habits), so the business situations on screen are
consequences of that simulation, not typed-in numbers.

| | |
|---|---|
| Frontend | Next.js 16 (App Router) · React 19 · TypeScript (strict) · Tailwind CSS 4 · shadcn-style components on Radix · Recharts · Lucide |
| Backend | Python 3.12+ · FastAPI · Pydantic 2 · SQLAlchemy 2 · Alembic · pandas |
| Database | PostgreSQL 16 (Docker Compose) |

## Run locally

Prerequisites: **Docker**, **Python 3.12+**, **Node.js 20.9+** (22 recommended).

```bash
# 1. Install dependencies and create env files (backend/.env, frontend/.env.local)
make setup

# 2. Start PostgreSQL (creates databases `ledgerlens` and `ledgerlens_test`)
make db-up

# 3. Create the schema and load the demo business (~2 years of history ending today)
make migrate
make seed

# 4. Run the API and the web app (two terminals)
make api     # http://localhost:8000  — API docs at http://localhost:8000/docs
make web     # http://localhost:3000
```

<details>
<summary>Without <code>make</code> (e.g. Windows)</summary>

```bash
docker compose up -d --wait db

cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt        # Windows: .venv\Scripts\pip
cp .env.example .env
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --reload --port 8000

# in another terminal
cd frontend
npm install
cp .env.example .env.local
npm run dev
```
</details>

**Port 5432 already in use?** Set `POSTGRES_PORT=5433` in a root `.env` file (see
`.env.example`) and change the port in `DATABASE_URL` / `TEST_DATABASE_URL` in `backend/.env`.

**Resetting the demo data.** `make seed` truncates every table and regenerates the demo
business with history ending *today*. Re-run it if you come back after a few days (otherwise
the most recent days have no transactions). Reproduce an exact dataset with
`python -m app.seed --anchor-date 2026-11-27 --random-seed 42`.

## Quality checks

```bash
make test        # backend: unit + integration tests (needs the database running)
make lint        # ruff (Python) + ESLint (TypeScript)
make typecheck   # tsc --noEmit
cd frontend && npm run build   # production build
```

The integration tests rebuild `ledgerlens_test` from the migrations, load a small dataset
whose answers were worked out by hand, and assert the API returns exactly those figures.

## What's in the box

- **Overview dashboard** — six KPIs vs the previous period with data-driven explanations,
  revenue trend (daily/weekly/monthly, with previous-period overlay), expense breakdown,
  top products with stock status, order volume, receivables ageing, inventory health with
  stock movement, paginated recent transactions, and computed alerts.
- **Data Imports** — CSV and Excel (.xlsx) upload, structural checks, column profiling and
  preview, suggested column mapping, row-level validation with spreadsheet row numbers, a
  dry-run preview with duplicate handling (skip / update / import anyway), all-or-nothing
  processing into expenses, customers or products, and a per-row results review.
  See [`docs/imports.md`](docs/imports.md).
- **API** — documented OpenAPI at `/docs`, consistent error envelope, health check with DB
  and migration status, request logging with request IDs.

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — layers, data flow, key decisions
- [`docs/database.md`](docs/database.md) — entities, constraints, deletion policies
- [`docs/metrics.md`](docs/metrics.md) — exact definition of every metric
- [`docs/imports.md`](docs/imports.md) — import workflow, duplicate rules and safety guarantees
- [`PROJECT_STATUS.md`](PROJECT_STATUS.md) — what is done, what is next, known issues

## Repository layout

```
backend/          FastAPI service (app/, migrations/, tests/)
frontend/         Next.js application
docs/             Architecture, database and metric documentation
infrastructure/   Docker support files (database init script)
docker-compose.yml
Makefile
```
