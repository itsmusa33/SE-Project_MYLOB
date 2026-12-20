# MYLOB Personalized Feed (SE-200)

Modular monolith, Layered/Clean architecture. FastAPI + PostgreSQL 16.

## Project Structure

```text
src/mylob/
  domain/          framework-free (NFR-04): model, ports (repository interfaces), ranking engine
  application/     FeedService, UserService, EventBus + observers, factory, cache, config
  infrastructure/  PostgreSQL adapters (SQLAlchemy Core, explicit parameterised SQL)
  api/             FastAPI app, routers, JWT, settings, composition root (container.py)
db/schema.sql      DDL, indexes, triggers, sample topics
db/seed_demo.sql   Deterministic D2 seed (5,000 users, 50,000 posts)
loadtest/          Locust 50-user mixed workload (80% GET /feed, 20% POST /interactions)
frontend/          Optional React + TypeScript + Vite demo client (http://localhost:3000)
tests/             Unit, architecture, Postgres integration, and FastAPI API tests
```

## Run

```bash
docker compose up -d db
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # then export the variables
uvicorn --factory mylob.api.app:app_factory --reload
```

Docs at http://localhost:8000/docs.

Optional React demo client (proxies `/api` and `/health` to `http://127.0.0.1:8000`):

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:3000.

## Tests

- Unit + architecture tests (no DB required; integration/API tests auto-skip): `pytest -v`
- Full suite against PostgreSQL: `MYLOB_TEST_DATABASE_URL=postgresql+psycopg://mylob:mylob@localhost:5432/mylob_test pytest -v`
- Architecture rule check: `lint-imports`
- D2 seed & load test: `make seed`, `make run`, `make loadtest` (install optional load-test extras via `pip install -e ".[dev,loadtest]"`)

## Continuous Integration (GitHub Actions)

The project uses GitHub Actions to automatically verify changes on every push and pull request.

The workflow is located at `.github/workflows/ci.yml` and contains two jobs:

### 1. Test Job

- Runs on Ubuntu.
- Starts a PostgreSQL 16 service container.
- Installs Python 3.11 and project development dependencies.
- Loads the database schema from `db/schema.sql`.
- Runs the architecture check using `lint-imports`.
- Runs unit and architecture tests using `pytest -v tests/test_*.py`.
- Runs PostgreSQL adapter integration tests using `pytest -v tests/integration`.
- Runs FastAPI API tests using `pytest -v tests/api`.

### 2. Frontend Job

- Runs on Ubuntu.
- Sets up Node.js 22.
- Installs frontend dependencies using `npm ci`.
- Builds the frontend using `npm run build`.

Both jobs must pass for the CI workflow to be fully successful.

### Run CI Checks Locally

Run the backend tests with a PostgreSQL test database:

```powershell
$env:MYLOB_TEST_DATABASE_URL="postgresql+psycopg://mylob:mylob@localhost:5432/mylob_test"
pytest -v tests/test_*.py
pytest -v tests/integration
pytest -v tests/api
lint-imports
```

Run the frontend build:

```powershell
cd frontend
npm ci
npm run build
```

## Verification Status (Honest)

| Area | Status |
|---|---|
| domain, application (ranking, filters, observers, event bus, services) | **71 unit/perf tests passing** against in-memory fakes (35 domain, 35 application, 1 performance) |
| JWT, settings, architecture rules (NFR-04 / NFR-05) | **12 tests passing** (7 API support + 5 architecture) + `lint-imports` (**2 kept, 0 broken**) |
| `infrastructure/postgres/*` SQL | **10 integration tests passing** against PostgreSQL 16.8 |
| `api/*` FastAPI layer | **7 end-to-end API tests passing** against PostgreSQL 16.8 (`EventBus` started & drained) |
| `frontend/*` React + TypeScript demo client | **Typecheck + Vite production build passing** (`npm run build`); live browser E2E verified (`1280x800`, `390x844`) |
| Seed data & `EXPLAIN (ANALYZE, BUFFERS)` (NFR-03) | **Verified** on 5k users / 50k posts (`75 MB` seeded, `120 MB` post-load; index scans confirmed) |
| Load test (50 users, 5 min, 80/20 mix, NFR-01 / NFR-02) | **14,426 reqs, 0.00% errors**: `GET /feed` p50=22 ms, p95=150 ms (<300 ms); `POST /interactions` p50=5 ms, p95=63 ms (target <=50 ms; see `REPORT.md`) |

## Design Notes

- Filter order default: `cold_start`, `seen`, `category`, `author` (author cap is the final, hard per-page count).
- CLICK rate-cap (E14) is a debounce: a click only moves affinity if the same user had no CLICK on that post in the previous 10 minutes (skipped clicks extend the quiet period).
- Page-1 requests recompute the feed and replace the cached snapshot, so older cursors become `cursor_expired`.
- `InteractionLogger` must stay the first subscribed observer; it flags duplicate LIKE/BOOKMARK so counters never double count.
