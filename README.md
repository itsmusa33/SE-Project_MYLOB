# MYLOB Personalized Feed

Interest-based personalized feed service built for SE-200 using FastAPI, PostgreSQL 16, and SQLAlchemy 2 Core, with an optional React + TypeScript frontend for demos.

## Project Structure

```text
src/mylob/
  domain/          Models, repository interfaces, candidate retrieval, scoring, and filters (stdlib only)
  application/     FeedService, UserService, EventBus, observers, cache, and config
  infrastructure/  PostgreSQL repositories using parameterized SQLAlchemy Core queries
  api/             FastAPI app, routers, JWT auth, settings, and DI container
db/
  schema.sql       Tables, enums, indexes, generated columns, and triggers
  seed_demo.sql    Deterministic seed script (5,000 users, 50,000 posts)
frontend/          Optional React + TypeScript + Vite client
loadtest/          Locust script (80% GET /feed, 20% POST /interactions)
tests/             Unit, architecture, PostgreSQL integration, and API tests
```

## Getting Started

Clone the repo and move into it:

```bash
git clone https://github.com/itsmusa33/SE-Project_MYLOB.git
cd SE-Project_MYLOB
```

Start PostgreSQL, set up a Python virtual environment, and launch the API:

```bash
docker compose up -d db
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env           # export variables before running
uvicorn --factory mylob.api.app:app_factory --reload
```

Once running locally, interactive OpenAPI docs are served at `/docs` on port `8000`.

### Optional Frontend

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server runs on port `3000` and proxies `/api` and `/health` requests to the backend on port `8000`.

## Running Tests and Checks

- Unit and architecture tests (DB and API tests skip automatically without a test database URL):
  ```bash
  pytest -v
  ```
- Full suite against PostgreSQL:
  ```bash
  MYLOB_TEST_DATABASE_URL=postgresql+psycopg://mylob:mylob@<db-host>:5432/mylob_test pytest -v
  ```
- Layer import boundary check:
  ```bash
  lint-imports
  ```
- Frontend typecheck and production build:
  ```bash
  cd frontend && npm run build
  ```
- Seed data and load test (`pip install -e ".[dev,loadtest]"` first):
  ```bash
  make seed
  make run
  make loadtest
  ```

## Test and Benchmark Summary

Full command outputs, query plans, and SRS notes are in [REPORT.md](REPORT.md).

- Domain, application, API support, and architecture tests run cleanly without a database; integration and API tests run against PostgreSQL 16 (and CI runs both backend and frontend build checks).
- Seeded dataset: 5,000 users and 50,000 posts (`75 MB` after seeding, `120 MB` after load testing), with index plans checked via `EXPLAIN (ANALYZE, BUFFERS)`.
- 5-minute Locust run with 50 concurrent users (14,426 requests, 0% errors):
  - `GET /api/v1/feed`: p50 22 ms, p95 150 ms
  - `POST /api/v1/interactions`: p50 5 ms, p95 63 ms

## Implementation Notes

- Ranking score: `0.40 * Interest + 0.25 * Recency + 0.20 * Engagement + 0.15 * FollowAffinity` (48-hour recency half-life).
- Default filter order: `cold_start`, `seen`, `category`, `author` (keeping the author cap as a hard per-page limit).
- Click affinity rate-cap uses a 10-minute debounce window: repeat clicks on the same post within 10 minutes extend the quiet period instead of updating affinity.
- Page-1 feed requests recompute and overwrite the cached snapshot, so older cursors return `cursor_expired`.
- `InteractionLogger` must stay subscribed first on the event bus because it flags duplicate `LIKE` and `BOOKMARK` events for downstream observers.
