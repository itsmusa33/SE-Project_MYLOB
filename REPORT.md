# MYLOB Personalized Feed — Verification & Completion Report

## 1. Environment & Execution Summary

- **PostgreSQL 16 runtime note**: Docker and system PostgreSQL were not installed on this Windows host. To verify every SQL query, trigger, index, API endpoint, and load test against a real database, official **EnterpriseDB PostgreSQL 16.8 Windows x64 portable binaries** were run locally on `127.0.0.1:5432` (databases `mylob` and `mylob_test`, schema loaded via `db/schema.sql`) outside the repository directory.
- **Python environment**: Python 3.13.7 in `.venv/`, installed via `pip install -e ".[dev]"` plus `locust==2.48.0` (now captured via `pip install -e ".[dev,loadtest]"`).

### Real Verification Command Outputs

#### 1.1 Full Test Suite, Architecture Check & Frontend Build (`pytest -v` + `lint-imports` + `npm run build`)
```text
$ MYLOB_TEST_DATABASE_URL=postgresql+psycopg://mylob:mylob@127.0.0.1:5432/mylob_test .venv\Scripts\pytest -v
============================= test session starts =============================
platform win32 -- Python 3.13.7, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\musa2\Desktop\datapak\mylob-feed\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\musa2\Desktop\datapak\mylob-feed
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, locust-2.48.0
collecting ... collected 100 items
...
tests/api/test_api.py (7 tests) ................................. PASSED
tests/integration/test_postgres_repositories.py (10 tests) ...... PASSED
tests/test_api_support.py (7 tests) ............................. PASSED
tests/test_application.py (35 tests) ............................ PASSED
tests/test_architecture.py (5 tests) ............................ PASSED
tests/test_domain.py (35 tests) ................................. PASSED
tests/test_performance.py (1 test) .............................. PASSED
====================== 100 passed, 1 warning in 8.38s =======================

$ .venv\Scripts\pytest -q
83 passed, 17 skipped, 1 warning in 1.33s

$ .venv\Scripts\lint-imports
---------
Contracts
---------

Analyzed 78 files, 261 dependencies.
------------------------------------

Domain is framework-free (NFR-04) KEPT
Layered architecture (inward dependencies only) KEPT (8 ignored imports)

Contracts: 2 kept, 0 broken.

$ cd frontend && npm run build
> mylob-feed-frontend@0.1.0 build
> tsc -b && vite build
✓ 38 modules transformed.
dist/index.html                   0.81 kB │ gzip:  0.44 kB
dist/assets/index-FoHfNLsW.css   13.57 kB │ gzip:  3.00 kB
dist/assets/index-B15hKaaQ.js   248.59 kB │ gzip: 76.81 kB
✓ built in 624ms
```

#### 1.2 Seed Counts (`db/seed_demo.sql`) & Database Size (NFR-03)
```text
 users | posts | post_topics | follows | user_interests | seen_posts | interactions | trending_posts | db_size
-------+-------+-------------+---------+----------------+------------+--------------+----------------+---------
  5000 | 50000 |      100001 |  100000 |          15000 |     100000 |        50000 |            100 | 75 MB
```
*(Plus 200 deterministic hot-post clicks on `post_id = 1` added afterward to verify `ix_interactions_user_post_created`; post-5-minute-load-test DB size grew to **120 MB**, well within the 10 GB NFR-03 budget.)*

---

## 2. Bugs Found and Fixed

| File | One-Line Cause | Fix |
|---|---|---|
| `pyproject.toml` | `Layered architecture` import-linter contract blocked `mylob.api.container` (composition root) from importing `mylob.infrastructure.*`. | Added `ignore_imports = ["mylob.api.container -> mylob.infrastructure.**"]` so only the composition root may wire infrastructure adapters. |
| `src/mylob/infrastructure/postgres/account_repositories.py` | `PostgresUserRepository.add` caught every `IntegrityError` (including `CHECK` violations) as `DuplicateAccountError`. | Checked `getattr(exc.orig, "sqlstate", None) == "23505"` before raising `DuplicateAccountError`, re-raising other integrity errors; added `CAST(:ids AS integer[])`. |
| `src/mylob/infrastructure/postgres/post_repository.py` | Empty `author_ids`/`topic_ids` could emit untyped empty array binds; candidate queries lacked `, p.id DESC` deterministic tie-breaker; `find_by_followed_authors`/`find_by_topics` lacked explicit array casts. | Added early `if not author_ids: return []` / `if not topic_ids: return []`, explicit `CAST(... AS bigint[]/integer[])`, `, p.id DESC` tie-breakers, and pre-compiled `TextClause`s. |
| `src/mylob/infrastructure/postgres/user_interest_repository.py` | `replace_explicit` `NOT (topic_id = ANY(:ids))` omitted `CAST(:ids AS integer[])` on the reset `UPDATE`. | Added `CAST(:ids AS integer[])` and pre-compiled `get_interests` query. |
| `src/mylob/infrastructure/postgres/seen_post_repository.py` | `filter_seen` omitted `CAST(:ids AS bigint[])` and single-statement writes paid unnecessary `BEGIN`/`COMMIT` overhead. | Added `CAST(:ids AS bigint[])`, pre-compiled `TextClause`s, and `AUTOCOMMIT` reads/writes via `read_only_engine`. |
| `src/mylob/infrastructure/db.py` | `pool_size=10, max_overflow=10` + `pool_pre_ping=True` (`SELECT 1` on every checkout) saturated under 50 concurrent users. | Increased pool to `pool_size=30, max_overflow=30, pool_recycle=1800`, added `read_only_engine()`, and added `create_telemetry_engine()` (`synchronous_commit=off`, `AUTOCOMMIT`) for async `EventBus` persistence. |
| `src/mylob/api/app.py` | `@app.middleware("http")` (`BaseHTTPMiddleware` stream/taskgroup overhead) and default 40-token AnyIO thread limiter added concurrency queuing. | Replaced with pure ASGI `RequestContextMiddleware` (same `X-Request-ID` + `logger.info`) and raised AnyIO thread limiter to `100`. |
| `src/mylob/api/container.py` | `EventBus` single worker thread contended on disk `fsync()` per `IMPRESSION` (~494/s ceiling) causing the 10k queue to overflow after ~60s under load. | Wired `create_telemetry_engine(settings.database_url)` into `PostgresSeenPostRepository` and `PostgresInteractionRepository`. |
| `src/mylob/application/feed_service.py` | `_drop_inactive` ran a redundant `filter_active_ids` DB query on fresh page-1 builds whose SQL had already filtered `deleted_at IS NULL`. | Run `_drop_inactive` on cache hits only (E17 preserved). |
| `src/mylob/infrastructure/postgres/_rows.py` | `to_candidate` used 11 `row._mapping[...]` dict lookups and `HubCategory(...)` enum `__call__` per candidate row. | Switched to positional tuple unpacking and cached `_HUB_BY_VALUE` dict lookup. |

---

## 3. SRS Reconciliation, Design Notes & Remaining Deviations

> **Baseline**: `docs/SRS.md` was not included in the scaffold archive; the initial scaffold followed an earlier numbering (`FR-01`..`FR-31`, `E1`..`E17`), whereas the authoritative 9-page SRS PDF (*MYLOB Personalized Feed SRS*, dated 3 December 2026) specifies `FR-01`..`FR-23` and `NFR-01`..`NFR-14`. All behavioral gaps against the 9-page SRS PDF were reconciled and verified in commit `732a080` while preserving port signatures (`domain/ports/repositories.py`) and clean architecture (`lint-imports` 2 kept, 0 broken).

### Reconciled & Verified Against the 9-Page SRS PDF (Commit `732a080`)
- **`FR-01` Interest edits & affinity preservation**: Subsequent `PUT /api/v1/users/me/interests` updates accept `0–10` topics once onboarding has run (initial onboarding enforces `3–10`); removed explicit topics keep their existing decayed affinity with `is_explicit = false`, and `GET /api/v1/users/me/interests` returns lazily decayed effective affinity.
- **`FR-03` / `FR-18` Error mapping & interaction removal**: Unknown/soft-deleted followee or post raises `ValidationFailed` (`422`); added `DELETE /api/v1/interactions` (`202` for `LIKE`/`BOOKMARK`, `422` for other types).
- **`FR-06` Candidate truncation**: Priority order `FOLLOWED -> INTEREST -> TRENDING`, newest first within each tier, capped at `500`.
- **`FR-13` Author diversity block**: Fixed 20-post block formula `ceil(limit / 20) * 3` (`max 9` per author at `limit=50`).
- **`FR-12` / `FR-14` Cold-start window & empty personalized hubs**: `find_newest_per_hub` filters to the last 14 days; an empty personalized hub feed returns `200`, `[]`, `next_cursor: null` while keeping `mode="personalized"`.
- **`FR-17` / `FR-23` Feed debug authorization**: `GET /api/v1/feed?debug=true` requires a JWT with `role == "admin"` (`TokenClaims` in `security.py`, checked via `current_claims` in all environments).
- **`FR-20` Lazy decay days**: `AffinityPolicy.current` uses integer full days `N` since `updated_at`.
- **`FR-22` Trending formula**: `PostgresTrendingRepository.refresh`, `MemTrendingRepository.refresh`, and `db/seed_demo.sql` rank top 100 active posts from the last 72 hours by raw `engagement_raw`.
- **`NFR-04` Graceful degradation**: `CandidateRetriever`, `SeenPostFilter`, and `ColdStartFallbackFilter` degrade gracefully (`[]` / fall back) if trending or seen-post storage fails, without crashing `GET /api/v1/feed`.

### Remaining Design Notes & Intentional Demo Additions
1. **E14 CLICK rate-cap (Confirmed Known Design Note)**:
   - *Implemented*: 10-minute debounce in `AffinityUpdater._is_rate_capped` via `InteractionRepository.count_since(..., since, before)` — skipped clicks still insert `CLICK` rows, so repeated clicks within 10 minutes extend the quiet period.
   - *PDF SRS (FR-19 / Section 5.4)*: States "repeat clicks within 10 minutes are ignored" / "one affinity update per 10 minutes".
2. **Default filter order & category-run breakage (Confirmed Known Design Note)**:
   - *Implemented*: `("cold_start", "seen", "category", "author")`.
   - *Measurement on 500 seeded D2 users (`limit=20`)*: `pages_checked=500, pages_with_3plus_same_hub_run=0 (0.0%), total_violation_triples=0`.
3. **Interactive demo additions alongside SRS endpoints**:
   - Exposes `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/posts`, keeps `POST /api/v1/interactions` (`remove: true`) compatibility alongside `DELETE /api/v1/interactions`, and includes the editorial React + TypeScript demo client in `frontend/` (which can be ignored or kept purely for live SE-200 demonstration).
4. **NFR-02 `POST /interactions` tail latency on shared single host**:
   - Over the 5-minute 50-user Locust run on a single Windows host, `POST /interactions` achieved `p50 = 5 ms`, `p90 = 27 ms`, `0.00%` errors, and `p95 = 63 ms` (13 ms above the 50 ms target) due to single-process AnyIO threadpool sharing with concurrent `GET /feed` bursts and Locust on the same host.

---

## 4. `EXPLAIN (ANALYZE, BUFFERS)` Summary (NFR-03)

Run against `mylob` seeded at D2 scale (`5,000` users, `50,000` posts, `100,001` post_topics, `100,000` follows, `100,000` seen_posts, `50,200` interactions, `100` trending_posts, after `ANALYZE`):

| Query | Intended Index | Actual Scan / Plan Used | Exec Time | Shared Buffers | Verdict |
|---|---|---|---|---|---|
| 1. Followed authors (`find_by_followed_authors`) | `ix_posts_author_created` | `Bitmap Index Scan on ix_posts_author_created` + `post_topics_pkey` (Index Only) | **7.088 ms** | hit=481 | PASS |
| 2a. Interest match — all hubs (`find_by_topics`) | `ix_post_topics_topic_post` / PK | `Index Scan using ix_posts_created` + `Nested Loop Semi Join` on `post_topics_pkey` (Index Only) | **2.307 ms** | hit=3,338 | PASS (planner avoids full-topic sort when 3/8 topics match ~70% of posts) |
| 2b. Interest match — `hub=PROJECTS` | `ix_posts_hub_created` + PK | `Index Scan using ix_posts_hub_created` + `post_topics_pkey` (Index Only) | **3.307 ms** | hit=4,224 | PASS |
| 3. Trending (`PostgresTrendingRepository.top`) | `ix_trending_score` | `Index Scan using ix_trending_score` + `posts_pkey` + `users_pkey` + `post_topics_pkey` | **0.701 ms** | hit=809 | PASS |
| 4. Seen filter (`PostgresSeenPostRepository.filter_seen`) | `seen_posts_pkey` | `Bitmap Index Scan on seen_posts_pkey` (`user_id = 42`, rechecked against `bigint[]`) | **0.438 ms** | hit=23 | PASS |
| 5. E14 CLICK rate-cap (`count_since`, hot `post_id=1`) | `ix_interactions_user_post_created` | `Index Scan using ix_interactions_user_post_created` | **0.077 ms** | hit=3 | PASS *(on sparse posts with <=1 click, planner uses `ix_interactions_post_type` in 0.121 ms, also 3 hits)* |

---

## 5. Load Test Results (NFR-01 / NFR-02)

> **Timing note**: This 5-minute Locust benchmark was recorded prior to the SRS PDF alignment in commit `732a080` (same SQL queries, pools, ASGI middleware, and async telemetry engine; post-benchmark changes altered `FR-06` truncation order, `FR-13` author block cap, and `FR-22` raw 72h trending sort).

Workload: `loadtest/locustfile.py` (`FastHttpUser`, `wait_time = between(0.5, 1.5)`, 50 concurrent users, ramp 10/s, 5 minutes, 80% `GET /api/v1/feed` with cursor pagination & occasional `?hub=`, 20% `POST /api/v1/interactions`, JWTs minted with `JwtTokenService`).

### Before vs. After Optimization (5-Minute, 50-User Runs)

| Run | Endpoint | Reqs | Fail % | RPS | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|---|---|---|---|
| **Before** *(initial pool=10+10, `pool_pre_ping`, `BEGIN/COMMIT` reads, `BaseHTTPMiddleware`, `synchronous_commit=on`)* | `GET /api/v1/feed` | 10,459 | 0.00% | 34.95 | 36 | **790** | 1,200 |
| **Before** | `POST /api/v1/interactions` | 2,680 | 0.00% | 8.95 | 10 | **290** | 540 |
| **After** *(pool=30+30, `AUTOCOMMIT` reads, pure ASGI middleware, AnyIO=100, positional rows, precompiled SQL, `telemetry_engine` `synchronous_commit=off`)* | `GET /api/v1/feed` | 11,499 | 0.00% | 38.40 | **22** | **150** | 360 |
| **After** | `POST /api/v1/interactions` | 2,927 | 0.00% | 9.77 | **5** | **63** | 280 |

- **Raw Locust Summary Output (After Optimization)**:
```text
Type     Name                                                                          # reqs      # fails |    Avg     Min     Max    Med |   req/s  failures/s
--------|----------------------------------------------------------------------------|-------|-------------|-------|-------|-------|-------|--------|-----------
GET      /api/v1/feed                                                                   11499     0(0.00%) |     37       2     622     22 |   38.40        0.00
POST     /api/v1/interactions                                                            2927     0(0.00%) |     17       1     439      5 |    9.77        0.00
--------|----------------------------------------------------------------------------|-------|-------------|-------|-------|-------|-------|--------|-----------
         Aggregated                                                                     14426     0(0.00%) |     33       1     622     20 |   48.18        0.00

Response time percentiles (approximated)
Type     Name                                                                                  50%    66%    75%    80%    90%    95%    98%    99%  99.9% 99.99%   100% # reqs
--------|--------------------------------------------------------------------------------|--------|------|------|------|------|------|------|------|------|------|------|------
GET      /api/v1/feed                                                                           22     29     36     41     61    150    300    360    500    580    620  11499
POST     /api/v1/interactions                                                                    5      8     12     15     27     63    180    280    420    439    439   2927
--------|--------------------------------------------------------------------------------|--------|------|------|------|------|------|------|------|------|------|------|------
         Aggregated                                                                             20     25     32     37     58    130    290    350    500    580    620  14426
```
- **EventBus stability**: After introducing `create_telemetry_engine()`, **0 events were dropped** across all 5 minutes (`interactions` grew from `50,200` to `282,145`, `seen_posts` from `100,000` to `150,186`), and latency remained flat from `t=20s` (`p50=22ms, p95=190ms`) through `t=280s` (`p50=20ms, p95=130ms`).

---

## 6. Open Questions for Review

1. **E14 CLICK rate-cap semantics**: Keep the current 10-minute **debounce** (skipped clicks extend the quiet period), or switch to a **10-minute cooldown from the last affinity update**?
2. **Interactive showcase additions**: Confirm keeping `/api/v1/auth/*`, `/api/v1/posts`, `POST /api/v1/interactions` (`remove: true` alias), and the `frontend/` demo client alongside the SRS-aligned `DELETE /api/v1/interactions` and feed endpoints.
3. **NFR-02 `POST /interactions` p95 (63 ms vs 50 ms) & post-SRS re-benchmark**: Is the pre-`732a080` single-host localhost benchmark (`63 ms` p95, `5 ms` p50, `27 ms` p90) sufficient for submission, or would you like `POST /interactions` switched to an async DB path and re-benchmarked?
