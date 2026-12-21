# MYLOB Personalized Feed (SE-200)

Modular monolith using Layered / Clean architecture. FastAPI + PostgreSQL 16 backend with a Reddit-style React + TypeScript + Vite frontend.

## Live Deployment

- **Frontend (Vercel):** https://frontend-lime-three-40.vercel.app
- **Backend API (Railway):** https://mylob-api-production.up.railway.app
- **OpenAPI / Swagger Docs:** https://mylob-api-production.up.railway.app/docs
- **Try it:** Click **Sign up** to create your own account, or click **Fill demo account** → **Log in** (`demo@mylob.app` / `DemoPassword123!`). Toggle **Dev** in the top-right corner to inspect ranking weights, mode, cursor status, telemetry notes, topic affinities, and raw post JSON.

## Project Structure

```text
src/mylob/
  domain/             framework-free (NFR-04): model, ports (repository interfaces), ranking engine
  application/        FeedService, UserService, EventBus + observers, factory, cache, config
  infrastructure/     PostgreSQL adapters (SQLAlchemy Core, explicit parameterised SQL)
  api/                FastAPI app, routers, JWT, settings, composition root (container.py)
db/schema.sql         DDL, indexes, triggers, default topics
db/seed_showcase.sql  Realistic showcase dataset for live demos (18 users, 48 posts)
db/seed_demo.sql      Deterministic D2 benchmark seed (5,000 users, 50,000 posts)
loadtest/             Locust 50-user mixed workload (80% GET /feed, 20% POST /interactions)
frontend/             React + TypeScript + Vite client (proxies /api and /health; Vercel rewrites in vercel.json)
Dockerfile            Production container image for the FastAPI API
railway.json          Railway deployment and /health check config
docs/                 Architecture guide, database guide, and demo walkthrough script
tests/                Unit, architecture, Postgres integration, and FastAPI API tests
```

## Run Locally

```bash
docker compose up -d db
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # then export the variables
uvicorn --factory mylob.api.app:app_factory --reload
```

Backend runs on port `8000` (Swagger UI at `/docs`, health check at `/health`).

Optional React client (Vite proxies `/api` and `/health` to the backend on port `8000`):

```bash
cd frontend && npm install && npm run dev
```

Frontend runs on port `3000`.

## Tests

- Unit + architecture tests (no DB required; integration/API tests auto-skip): `pytest -v`
- Full suite against PostgreSQL: `MYLOB_TEST_DATABASE_URL=postgresql+psycopg://mylob:mylob@localhost:5432/mylob_test pytest -v`
- Architecture rule check: `lint-imports`
- D2 seed & load test: `make seed`, `make run`, `make loadtest` (install optional load-test extras via `pip install -e ".[dev,loadtest]"`)

## Continuous Integration (GitHub Actions)

The workflow at `.github/workflows/ci.yml` runs on every push and pull request with two jobs:

### 1. Test Job

- Runs on Ubuntu with a PostgreSQL 16 service container.
- Installs Python 3.11 and project development dependencies.
- Loads `db/schema.sql`.
- Runs `lint-imports`, unit/architecture tests (`tests/test_*.py`), PostgreSQL integration tests (`tests/integration`), and FastAPI API tests (`tests/api`).

### 2. Frontend Job

- Runs on Ubuntu with Node.js 22.
- Installs dependencies with `npm ci` and verifies `npm run build`.

### Run CI Checks Locally

```powershell
$env:MYLOB_TEST_DATABASE_URL="postgresql+psycopg://mylob:mylob@localhost:5432/mylob_test"
pytest -v tests/test_*.py
pytest -v tests/integration
pytest -v tests/api
lint-imports
```

```powershell
cd frontend
npm ci
npm run build
```

## Verification Status

| Area | Status |
|---|---|
| domain, application (ranking, filters, observers, event bus, services) | **79 unit/perf tests passing** (5 subtests passed) against in-memory fakes |
| JWT, settings, architecture rules (NFR-04 / NFR-05) | **14 tests passing** (API support + architecture) + `lint-imports` (**2 kept, 0 broken**) |
| `infrastructure/postgres/*` SQL | **10 integration tests passing** against PostgreSQL 16 |
| `api/*` FastAPI layer | **8 end-to-end API tests passing** against PostgreSQL 16 (`EventBus` started & drained) |
| Full backend suite (`MYLOB_TEST_DATABASE_URL` set) | **111 passed, 0 failed, 0 skipped** |
| `frontend/*` React + TypeScript client | **Typecheck + Vite production build passing** (`npm run build`); live browser E2E verified on Vercel |
| Seed data & `EXPLAIN (ANALYZE, BUFFERS)` (NFR-03) | **Verified** on 5k users / 50k posts (`75 MB` seeded, `120 MB` post-load; index scans confirmed) |
| Load test (50 users, 5 min, 80/20 mix, NFR-01 / NFR-02) | **14,426 reqs, 0.00% errors**: `GET /feed` p50=22 ms, p95=150 ms (<300 ms); `POST /interactions` p50=5 ms, p95=63 ms (target <=50 ms; see `REPORT.md`) |

## Design Notes

- Filter order default: `cold_start`, `seen`, `category`, `author` (author cap is the final, hard per-page count).
- CLICK rate-cap (E14) is a debounce: a click only moves affinity if the same user had no CLICK on that post in the previous 10 minutes (skipped clicks extend the quiet period).
- Page-1 requests recompute the feed and replace the cached snapshot, so older cursors become `cursor_expired`.
- `InteractionLogger` must stay the first subscribed observer; it flags duplicate LIKE/BOOKMARK so counters never double count.
- Production deploys use `db/seed_showcase.sql` for realistic posts and users, while `db/seed_demo.sql` stays intact for 5k-user / 50k-post scale and `EXPLAIN ANALYZE` checks.

## Team Ownership

| Team Member | Ownership / Responsibilities |
|---|---|
| Musa | Domain layer, ranking engine, and feed-ranking logic |
| Shahzaib | PostgreSQL database, schema, SQL adapters, and database integration |
| Huzaifa | FastAPI backend, API integration, Locust load testing, and GitHub Actions CI |
| Hassaan | React + TypeScript frontend and user interface |

## Quick Grading & Demo Instructions

### 1. Live Demo (Zero Setup)

Open https://frontend-lime-three-40.vercel.app, sign up or use **Fill demo account** → **Log in**, and toggle **Dev** in the top-right corner when demonstrating ranking details.

### 2. Local Setup Prerequisites

- Python 3.11+
- Node.js 22+
- Docker Desktop with Docker Compose

### 3. Start Database & API

```powershell
docker compose up -d db
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
# Set a MYLOB_JWT_SECRET of at least 32 characters in .env
uvicorn --factory mylob.api.app:app_factory --reload
```

Load realistic demo data (`db/seed_showcase.sql`) or the 50k-post benchmark dataset (`db/seed_demo.sql`):

```powershell
Get-Content db/seed_showcase.sql -Raw | docker compose exec -T db psql -U mylob -d mylob -v ON_ERROR_STOP=1
```

### 4. Start the Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open port `3000` in your browser.
