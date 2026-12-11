# MYLOB Personalized Feed (SE-200)

Modular monolith, Layered/Clean architecture. FastAPI + PostgreSQL.

```
src/mylob/
  domain/          framework-free (NFR-04): model, ports (repository interfaces), ranking engine
  application/     FeedService, UserService, EventBus + observers, factory, cache, config
  infrastructure/  PostgreSQL adapters (SQLAlchemy Core, explicit parameterised SQL)
  api/             FastAPI app, routers, JWT, settings, composition root (container.py)
db/schema.sql      DDL, indexes, sample topics
tests/             unittest/pytest; in-memory repository fakes in tests/support
```

## Run
```
docker compose up -d db
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # then export the variables
uvicorn --factory mylob.api.app:app_factory --reload
```
Docs at http://localhost:8000/docs. Tests: `pytest` (or `PYTHONPATH=src python -m unittest discover -s tests -t .`).
Architecture rule check: `lint-imports`.

## Verification status (honest)
| Area | Status |
|---|---|
| domain, application (ranking, filters, observers, event bus, services) | 78 tests passing against in-memory repositories |
| JWT, settings, architecture rules (NFR-04) | tested |
| `infrastructure/postgres/*` SQL | written, compiled, **never run against a real PostgreSQL** |
| `api/*` FastAPI layer | written, compiled, **never executed** (FastAPI not installed where it was written) |
| Load test, EXPLAIN checks, seed data | **not done** |

## Design notes
- Filter order default: cold_start, seen, category, author (author cap is the final, hard per-page count).
- CLICK rate-cap (E14) is a debounce: a click only moves affinity if the same user had no CLICK on that post in the previous 10 minutes (skipped clicks extend the quiet period).
- Page-1 requests recompute the feed and replace the cached snapshot, so older cursors become `cursor_expired`.
- InteractionLogger must stay the first subscribed observer; it flags duplicate LIKE/BOOKMARK so counters never double count.
