# Case desk: everyday commands. Run `make` to list them.

-include .env

APP_DB_PASSWORD ?= casedesk
PY := backend/.venv/bin
DEV_DATABASE_URL  ?= postgresql+asyncpg://casedesk:$(APP_DB_PASSWORD)@localhost:5432/casedesk
E2E_BASE_URL ?= http://localhost:8000
TEST_DATABASE_URL ?= postgresql+asyncpg://casedesk:$(APP_DB_PASSWORD)@localhost:5432/casedesk_test

.DEFAULT_GOAL := help
.PHONY: help install hooks up down reset logs test test-unit test-integration test-e2e lint format migrate migration check

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

install: ## Create backend/.venv and install the app with dev tools
	python3 -m venv backend/.venv
	$(PY)/pip install --upgrade pip
	$(PY)/pip install -e "backend[dev]" pre-commit

hooks: ## Run lint and format checks before each commit
	$(PY)/pre-commit install

up: ## Build and start the whole stack
	docker compose up --build -d
	@echo "API docs: http://localhost:8000/docs"

down: ## Stop the stack, keeping the data
	docker compose down

reset: ## Stop the stack and DELETE the local database and uploads
	docker compose down --volumes

logs: ## Follow the API, relay and worker logs
	docker compose logs -f api relay worker

test: ## Unit and integration tests (needs PostgreSQL on localhost:5432)
	cd backend && DATABASE_URL=$(TEST_DATABASE_URL) .venv/bin/pytest -q tests/unit tests/integration

test-unit: ## Unit tests only: no database, about a second
	cd backend && .venv/bin/pytest -q tests/unit

test-integration: ## Integration tests: the API against a real PostgreSQL
	cd backend && DATABASE_URL=$(TEST_DATABASE_URL) .venv/bin/pytest -q tests/integration

test-e2e: ## End-to-end tests against the running stack (run make up first)
	cd backend && E2E_BASE_URL=$(E2E_BASE_URL) .venv/bin/pytest -q tests/e2e

lint: ## Ruff lint and format check
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .

format: ## Fix what Ruff can fix and reformat
	cd backend && .venv/bin/ruff check --fix . && .venv/bin/ruff format .

migrate: ## Apply migrations to the development database
	cd backend && DATABASE_URL=$(DEV_DATABASE_URL) .venv/bin/alembic upgrade head

migration: ## Generate a migration: make migration m="what changed"
	@test -n "$(m)" || (echo 'Usage: make migration m="what changed"' && exit 1)
	cd backend && DATABASE_URL=$(DEV_DATABASE_URL) .venv/bin/alembic revision --autogenerate -m "$(m)"

check: lint ## Everything CI runs: lint, migrations match the models, tests
	cd backend && ENV=test DATABASE_URL=$(TEST_DATABASE_URL) .venv/bin/alembic upgrade head
	cd backend && ENV=test DATABASE_URL=$(TEST_DATABASE_URL) .venv/bin/alembic check
	$(MAKE) test
