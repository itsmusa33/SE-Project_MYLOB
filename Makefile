```makefile
PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
DB_URL ?= postgresql+psycopg://mylob:mylob@localhost:5432/mylob
TEST_DB_URL ?= postgresql+psycopg://mylob:mylob@localhost:5432/mylob_test
PSQL_URL ?= postgresql://mylob:mylob@localhost:5432/mylob

.PHONY: setup db test lint seed verify-seed run loadtest frontend-setup frontend

setup:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -e ".[dev]"

db:
	docker compose up -d db

test:
	MYLOB_TEST_DATABASE_URL=$(TEST_DB_URL) $(BIN)/pytest -v

lint:
	$(BIN)/lint-imports

seed:
	psql "$(PSQL_URL)" -v ON_ERROR_STOP=1 -f db/seed_demo.sql

verify-seed:
	psql "$(PSQL_URL)" -v ON_ERROR_STOP=1 -f db/verify_seed.sql

run:
	MYLOB_DATABASE_URL=$(DB_URL) $(BIN)/uvicorn --factory mylob.api.app:app_factory --host 127.0.0.1 --port 8000

loadtest:
	$(BIN)/locust -f loadtest/locustfile.py --headless -u 50 -r 10 -t 5m --host http://127.0.0.1:8000 --only-summary

frontend-setup:
	cd frontend && npm install

frontend:
	cd frontend && npm run dev
```