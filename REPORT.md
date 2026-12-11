# MYLOB Personalized Feed — Verification & Completion Report

## 1. Environment & Execution Summary

- **PostgreSQL 16 runtime note**: Docker and system PostgreSQL were not installed on this Windows host. To verify every SQL query, trigger, index, API endpoint, and load test against a real database, official **EnterpriseDB PostgreSQL 16.8 Windows x64 portable binaries** were run locally on `127.0.0.1:5432` (databases `mylob` and `mylob_test`, schema loaded via `db/schema.sql`) outside the repository directory.
- **Python environment**: Python 3.13.7 in `.venv/`, installed via `pip install -e ".[dev]"` plus `locust==2.48.0`.

### Real Verification Command Outputs

#### 1.1 Full Test Suite & Architecture Check (`pytest -v` + `lint-imports`)
```text
$ MYLOB_TEST_DATABASE_URL=postgresql+psycopg://mylob:mylob@127.0.0.1:5432/mylob_test .venv\Scripts\pytest -v
============================= test session starts =============================
platform win32 -- Python 3.13.7, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\musa2\Desktop\datapak\mylob-feed\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\musa2\Desktop\datapak\mylob-feed
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, locust-2.48.0
collecting ... collected 95 items
...
tests/api/test_api.py (7 tests) ................................. PASSED
tests/integration/test_postgres_repositories.py (10 tests) ...... PASSED
tests/test_api_support.py (7 tests) ............................. PASSED
tests/test_application.py (35 tests) ............................ PASSED
tests/test_architecture.py (5 tests) ............................ PASSED
tests/test_domain.py (30 tests) ................................. PASSED
tests/test_performance.py (1 test) .............................. PASSED
======================= 95 passed, 1 warning in 6.80s ========================

$ .venv\Scripts\lint-imports
---------
Contracts
---------

Analyzed 78 files, 256 dependencies.
------------------------------------

Domain is framework-free (NFR-04) KEPT
Layered architecture (inward dependencies only) KEPT (8 ignored imports)

Contracts: 2 kept, 0 broken.
```

Without `MYLOB_TEST_DATABASE_URL` set, the 17 DB/API tests skip cleanly (`78 passed, 17 skipped in 2.36s`).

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

## 3. SRS Conflicts, Deviations & Unsatisfied Items

> **Missing `docs/SRS.md` & Version Mismatch**: `docs/SRS.md` was not included in the scaffold archive. The scaffold, existing 78 tests, and task prompt follow an earlier SRS numbering (`FR-01`..`FR-31`, `E1`..`E17`, `NFR-01`..`NFR-13`), whereas the attached SRS PDF (*MYLOB Personalized Feed SRS*, dated 3 December 2026) uses `FR-01`..`FR-23` and `NFR-01`..`NFR-14`. Per instructions, existing ranking behaviour, port signatures, and passing tests were **not** silently altered; every conflict is listed below for your decision.

1. **E14 CLICK rate-cap (Confirmed Known Design Note)**:
   - *Implemented*: 10-minute debounce in `AffinityUpdater._is_rate_capped` via `InteractionRepository.count_since(..., since, before)` — skipped clicks still insert `CLICK` rows, so repeated clicks within 10 minutes extend the quiet period.
   - *PDF SRS (FR-19 / Section 5.4)*: States "repeat clicks within 10 minutes are ignored" / "one affinity update per 10 minutes".
2. **Default filter order & category-run breakage (Confirmed Known Design Note)**:
   - *Implemented*: `("cold_start", "seen", "category", "author")`.
   - *Measurement on 500 seeded D2 users (`limit=20`)*: `pages_checked=500, pages_with_3plus_same_hub_run=0 (0.0%), total_violation_triples=0`. On balanced multi-hub/multi-author D2 data, `AuthorDiversityFilter` did not break `CategoryDiversityFilter` runs, though a concentrated prolific author posting >3 items in one hub can trigger deferral that places 3 same-hub items adjacent.
3. **FR-01 (PDF) Removed explicit interests & `0-10` vs `3-10` edits**:
   - *Code & tests (`test_application.py`)*: Always enforces `3-10` topics on `PUT /users/me/interests` (`MIN_INTERESTS=3`), and `replace_explicit` resets removed explicit topics to `affinity = 0.0, is_explicit = false`.
   - *PDF SRS FR-01*: Allows `0-10` topics on subsequent edits and keeps the existing affinity with `is_explicit = false` so it decays lazily below `0.3`.
4. **Scope & endpoints (PDF Sec 1.2, 5.1 vs Code)**:
   - *Code*: Exposes `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/posts`, and handles removals via `POST /api/v1/interactions` (`remove: true`).
   - *PDF SRS*: Marks login/registration and post authoring out of scope (host-provided) and lists `DELETE /interactions` instead of `remove: true`.
5. **Status code for unknown followee / unknown post (PDF FR-03, FR-18 vs Code)**:
   - *Code*: Returns `404 Not Found` (`NotFound` exception handler).
   - *PDF SRS*: Specifies `422`.
6. **Candidate truncation at 500 (PDF FR-06 vs Code)**:
   - *Code (`CandidateRetriever._merge`)*: Takes `FOLLOWED`, `INTEREST`, `TRENDING` round-robin up to 500.
   - *PDF SRS FR-06*: Specifies keeping up to 500 in priority order `followed, interest, trending, then newest first`.
7. **Author diversity cap formula (PDF FR-13 vs Code)**:
   - *Code (`AuthorDiversityFilter`)*: `round(3 * limit / 20)` -> max `8` per author at `limit=50`.
   - *PDF SRS FR-13*: `ceil(limit / 20) * 3` -> max `9` per author at `limit=50`.
8. **Cold-start `find_newest_per_hub` & empty-hub fallback (PDF FR-12, FR-14 vs Code)**:
   - *Code*: `find_newest_per_hub` has no 14-day filter; when 0 eligible candidates exist (e.g. an empty hub), `ColdStartFallbackFilter` sets `mode="cold_start"` even when returning `[]`.
   - *PDF SRS FR-12 / FR-14*: Specifies newest post *within 14 days* per hub, and empty hub returning `200`, `[]`, `next_cursor: null`.
9. **`debug=true` authorization (PDF FR-17, FR-23 vs Code)**:
   - *Code*: Gated globally via `MYLOB_ALLOW_FEED_DEBUG` environment setting (`403` when false).
   - *PDF SRS*: Requires restricting `debug=true` to JWT tokens carrying an `admin` role in all environments.
10. **Affinity decay days (PDF FR-20 vs Code)**:
    - *Code (`AffinityPolicy.current`)*: Uses continuous fractional days `(now - updated_at).total_seconds() / 86400.0`.
    - *PDF SRS FR-20*: Specifies `N = full days since last_updated`.
11. **Trending formula & window (PDF Ch. 2 / FR-22 vs Code)**:
    - *Code*: `PostgresTrendingRepository.refresh` scores by `engagement_raw * 0.5^(age_hours/24)` over 72h; `MemTrendingRepository.refresh` sorts by raw engagement with no time window.
    - *PDF SRS*: Defines trending as top 100 posts from the last 72 hours by raw engagement.
12. **Degraded mode when trending/interaction storage fails (PDF NFR-04)**:
    - *Code*: `FeedService` catches failures in `_publish_impressions`, but does **not** catch DB exceptions from `trending_repo.top()` or `seen_repo.filter_seen()`.
13. **NFR-02 `POST /interactions` tail latency on shared single host**:
    - Over the 5-minute 50-user Locust run on a single Windows host, `POST /interactions` achieved `p50 = 5 ms`, `p90 = 27 ms`, `0.00%` errors, but `p95 = 63 ms` (13 ms above the 50 ms target) due to single-process GIL / AnyIO threadpool sharing with concurrent `GET /feed` bursts and Locust on the same host.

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

1. **SRS baseline reconciliation**: Should the codebase align with the **3 December 2026 PDF SRS** on the 12 items in Section 3 (specifically `FR-01` `0-10` edits + preserving removed explicit affinity, `FR-06` non-round-robin truncation order, `FR-13` `ceil(limit/20)*3`, `FR-14` 14-day window on `find_newest_per_hub`, `FR-17/23` JWT `admin` role for `debug=true`, `FR-20` integer decay days, `FR-22` raw 72h trending without 24h decay, and `422` vs `404` on unknown followee/post), or keep the current scaffold/test behaviour?
2. **E14 CLICK rate-cap semantics**: Keep the current 10-minute **debounce** (skipped clicks extend the quiet period), or switch to a **10-minute cooldown from the last affinity update** (requires tracking affinity-update timestamps or querying only updates)?
3. **NFR-04 degraded mode**: Should `GET /feed` catch PostgreSQL errors from `TrendingRepository.top()` and `SeenPostRepository.filter_seen()` so the feed still returns `200` if trending/interaction storage is temporarily unavailable?
4. **NFR-02 `POST /interactions` p95 (63 ms vs 50 ms)**: Is 63 ms p95 (5 ms p50, 27 ms p90) on a shared single-host localhost benchmark acceptable, or would you like `POST /interactions` decoupled from AnyIO's sync threadpool (e.g., async handler/pool) and re-benchmarked?
