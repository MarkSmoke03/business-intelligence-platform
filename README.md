# LedgerLens

**Business Operations Intelligence Platform** — turns fragmented operational data
(sales, invoices, payments, stock, expenses) into business metrics and insights for
small and medium-sized businesses.

> Independent portfolio project. Not affiliated with any company. The demo business,
> *Kafue Valley Distributors Ltd*, and all of its customers, suppliers and people are fictional.

**New here? Read [`START_HERE.txt`](START_HERE.txt)** — installation, start-up, a guided tour,
troubleshooting, and how the whole system works.

Every figure on screen is **calculated by the API from database records** — nothing is
hard-coded. The demo data is produced by a deterministic *simulation* of two years of trading
(orders consuming stock, purchase orders with supplier lead times, customers paying according
to their habits, rainy-season delivery delays), so the situations on screen are consequences
of that simulation, not typed-in numbers.

| | |
|---|---|
| Frontend | Next.js 16 (App Router) · React 19 · TypeScript (strict) · Tailwind CSS 4 · shadcn-style components on Radix · Recharts · Lucide · Vitest |
| Backend | Python 3.12+ · FastAPI · Pydantic 2 · SQLAlchemy 2 · Alembic · pandas · openpyxl |
| Database | PostgreSQL 16 (Docker Compose) |

## Run locally

Prerequisites: **Docker**, **Python 3.12+**, **Node.js 20.9+** (22 recommended).

```bash
make setup      # install dependencies, create backend/.env and frontend/.env.local
make db-up      # start PostgreSQL (creates `ledgerlens` and `ledgerlens_test`)
make migrate    # create the schema
make seed       # load the demo business (history ending today)
make api        # terminal 1 → http://localhost:8000  (API docs: /docs)
make web        # terminal 2 → http://localhost:3000
```

Sign in as **natasha.banda@kafuevalley.example** with password **ledgerlens-demo**
(other demo roles are listed on the sign-in page and in `START_HERE.txt`).
Windows commands without `make` are in `START_HERE.txt` § A4.

## What's in the box

- **Overview** — six KPIs vs the previous period with data-driven explanations; revenue trend
  (daily/weekly/monthly) with previous-period overlay; expenses; top products; order volume;
  receivables ageing; inventory health; transactions; computed alerts.
- **Sales** — revenue by category, customer type and province; top customers; delivery
  performance by route; product table; searchable, filterable transactions.
- **Finance** — monthly P&L; cash flow from actual payments; DSO; payables (incl. overdue and
  committed); expenses by month.
- **Inventory** — stock, value and days of cover for every SKU; slow movers; open and late
  purchase orders; supplier on-time performance.
- **Customers** — balances, credit use and payment speed for every account; customer profiles
  with monthly revenue, open invoices, orders and top products.
- **Data Imports** — CSV and Excel upload, structural checks, column profiling and preview,
  suggested mapping, row-level validation, dry-run preview with duplicate handling, all-or-nothing
  processing, per-row results and import history.
- **Reports** — seven CSV exports (management summary, P&L, aged receivables, customer balances,
  stock valuation, sales by product, expense register).
- **Accounts** — sign-in with server-side sessions, roles (owner, manager, analyst, viewer),
  per-business data isolation, owner-editable settings, password change.

## Quality checks

```bash
make test        # 190 backend tests (unit + integration on PostgreSQL) + 15 frontend tests
make lint        # ruff (Python) + ESLint (TypeScript)
make typecheck   # tsc --noEmit
```

GitHub Actions runs the same checks — plus `alembic check` and a production build — on every
push (`.github/workflows/ci.yml`).

## Documentation

- [`START_HERE.txt`](START_HERE.txt) — how to run it, and how it works ("the brain")
- [`LEARNING_GUIDE.txt`](LEARNING_GUIDE.txt) — a guided tour of the concepts and code, with hands-on exercises
- [`docs/architecture.md`](docs/architecture.md) — layers, data flow, authentication, testing
- [`docs/database.md`](docs/database.md) — entities, constraints, deletion policies, migrations
- [`docs/metrics.md`](docs/metrics.md) — exact definition of every metric
- [`docs/imports.md`](docs/imports.md) — import workflow, duplicate rules, safety guarantees
- [`PROJECT_STATUS.md`](PROJECT_STATUS.md) — completed work, decisions, known issues, next steps

## Repository layout

```
backend/          FastAPI service (app/, migrations/, tests/)
frontend/         Next.js application (app/, components/, features/, lib/, tests/)
docs/             Architecture, database, metric and import documentation
infrastructure/   Docker support files (database init script)
.github/          CI workflow
docker-compose.yml · Makefile · START_HERE.txt
```
