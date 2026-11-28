# Convenience commands. Each target is a thin wrapper; README.md lists the raw commands too.
.PHONY: db-up db-down setup migrate seed api web test lint typecheck check

PY := backend/.venv/bin

db-up:            ## Start PostgreSQL in Docker and wait until it is healthy
	docker compose up -d --wait db

db-down:          ## Stop PostgreSQL (data is kept in the Docker volume)
	docker compose stop db

setup:            ## Install backend and frontend dependencies, create env files
	python3 -m venv backend/.venv
	$(PY)/pip install -r backend/requirements-dev.txt
	cd frontend && npm install
	test -f backend/.env || cp backend/.env.example backend/.env
	test -f frontend/.env.local || cp frontend/.env.example frontend/.env.local

migrate:          ## Apply database migrations
	cd backend && .venv/bin/alembic upgrade head

seed:             ## Reset the database and load the demo business
	cd backend && .venv/bin/python -m app.seed

api:              ## Run the FastAPI server on :8000
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

web:              ## Run the Next.js dev server on :3000
	cd frontend && npm run dev

test:             ## Backend tests (unit + integration against ledgerlens_test) and frontend tests
	cd backend && .venv/bin/pytest
	cd frontend && npm test

lint:
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .
	cd frontend && npm run lint

typecheck:
	cd frontend && npm run typecheck

check: lint typecheck test
