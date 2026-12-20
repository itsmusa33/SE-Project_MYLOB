# MYLOB Feed Architecture

MYLOB is a modular monolith following Layered/Clean Architecture (`api` and `infrastructure` depend inward on `application` and `domain`).

## Layer Boundaries

- **`src/mylob/domain/`** — Pure Python standard library only. Holds value objects, entities, affinity decay rules, repository ports (`domain/ports/repositories.py`), and the ranking pipeline (`retriever.py`, `scorer.py`, `strategies.py`, `filters.py`, `pipeline.py`).
- **`src/mylob/application/`** — Orchestrates feed reads, caching, user actions, and async event delivery (`FeedService`, `UserService`, `EventBus`, observers, and config). Depends only on `domain/`.
- **`src/mylob/infrastructure/`** — Implements repository ports using SQLAlchemy 2 Core and parameterized PostgreSQL queries. Includes separate read-only (`AUTOCOMMIT`) and telemetry (`synchronous_commit=off`) engines.
- **`src/mylob/api/`** — FastAPI routers, request/response schemas, JWT auth, settings, and the composition root (`container.py`).

These rules are enforced on every test run by `tests/test_architecture.py` and `lint-imports` (`pyproject.toml`). Only `mylob.api.container` is allowed to import `mylob.infrastructure.*`.

## 4-Stage Feed Pipeline

```mermaid
flowchart LR
    Req["FeedRequest"] --> S1["Stage 1: CandidateRetriever"]
    S1 -->|"up to 500 posts (FR-06)"| S2["Stage 2: RelevanceScorer + RankingStrategy"]
    S2 --> S3a["ColdStartFallbackFilter (FR-12, FR-14)"]
    S3a --> S3b["SeenPostFilter (FR-15)"]
    S3b --> S3c["CategoryDiversityFilter (FR-13)"]
    S3c --> S3d["AuthorDiversityFilter (FR-13)"]
    S3d --> Cache["Snapshot Cache + Cursor Page"]
    Cache --> S4["Stage 4: Async EventBus (IMPRESSION)"]
```

1. **Candidate Generation (`CandidateRetriever`)**: Pulls posts within the 30-day window from followed authors, positive-affinity topics, and 72h trending, excludes own/soft-deleted rows, deduplicates by `post_id` (merging source labels), and caps at 500 in priority order (`followed -> interest -> trending`, newest first).
2. **Relevance Scoring (`RelevanceScorer` + `WeightedLinearStrategy`)**: Normalizes four signals to `[0, 1]` and computes:
   `0.40 * Interest + 0.25 * Recency(48h half-life) + 0.20 * Engagement(log-damped) + 0.15 * FollowAffinity`
   Ties break deterministically by `created_at DESC`, then `post_id DESC`.
3. **Re-Ranking Filters (Pipes & Filters)**: Runs in order `cold_start -> seen -> category -> author` so the author cap (`3` per 20-post block, `ceil(limit / 20) * 3` per page) is enforced as a hard per-page limit.
4. **Telemetry (`EventBus`)**: Page impressions and interactions publish asynchronously to the in-process worker thread so read/write latencies stay decoupled from database updates.

## Async Interaction Telemetry

```mermaid
sequenceDiagram
    participant API as FastAPI / FeedService
    participant Bus as EventBus Worker
    participant Log as InteractionLogger
    participant Cnt as EngagementCounter
    participant Aff as AffinityUpdater
    participant Seen as SeenMarker

    API->>Bus: publish PostInteractedEvent (202 Accepted)
    Bus->>Log: handle event first (critical)
    Note over Log: flags duplicate LIKE/BOOKMARK
    Log-->>Bus: duplicate flag set
    Bus->>Cnt: update likes/bookmarks/comments (skip if duplicate)
    Bus->>Aff: update topic affinity (10-min CLICK debounce)
    Bus->>Seen: upsert seen_posts on IMPRESSION
```

`InteractionLogger` must remain subscribed first because downstream observers rely on its duplicate detection to avoid double-counting `LIKE` and `BOOKMARK` events.

## Design Patterns & Degraded Mode

- **Strategy (`RankingStrategy`)**: Swappable scoring algorithms (`WeightedLinearStrategy`, `RecencyOnlyStrategy`).
- **Pipes and Filters (`FeedFilter`)**: Composable `FeedState -> FeedState` transformations configured via `FeedConfig.filter_order`.
- **Observer (`EventBus` / `FeedObserver`)**: Non-blocking worker thread with retry and error isolation (non-critical observer failures never abort downstream observers).
- **Repository (`domain/ports/repositories.py`)**: Dependency-inversion interfaces allowing unit tests to run against in-memory fakes and production to run against PostgreSQL 16.
- **Graceful Degradation (`NFR-04`)**: If trending or seen-post storage raises an error, `CandidateRetriever`, `ColdStartFallbackFilter`, and `SeenPostFilter` log a warning and fall back instead of failing `GET /api/v1/feed`.
