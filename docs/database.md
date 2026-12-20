# MYLOB Database Guide

## 1. Overview

MYLOB uses PostgreSQL as its primary relational database. It stores user accounts, topics, interests, follows, posts, interactions, seen-post records, and trending-post information.

The database design supports the personalized feed system while maintaining data integrity and efficient retrieval.

The schema is defined in `db/schema.sql`.

## 2. Database Schema

The database uses two PostgreSQL ENUM types:

- `hub_category`: Represents the available post categories.
- `interaction_type`: Represents interaction types such as LIKE, CLICK, IMPRESSION, COMMENT, and BOOKMARK.

### Main Tables

| Table | Purpose |
|---|---|
| `users` | Stores user accounts and account status. |
| `topics` | Stores available interest topics. |
| `user_interests` | Stores user interests, affinity values, and explicit-interest status. |
| `follows` | Stores follower-followee relationships. |
| `posts` | Stores posts, their categories, counters, and creation details. |
| `post_topics` | Connects posts with their associated topics. |
| `interactions` | Records user interactions with posts. |
| `seen_posts` | Tracks posts already seen by users. |
| `trending_posts` | Stores the current trending-post ranking. |

### Important Database Features

**Generated Engagement Column**

The `posts` table contains `engagement_raw`, a PostgreSQL STORED generated column. It calculates raw engagement using the post's interaction counters:

`engagement_raw = like_count + 2 × comment_count + 3 × bookmark_count`

This avoids repeatedly calculating the same expression when retrieving trending posts.

**Tag Limit Trigger**

The `enforce_max_post_tags` trigger enforces the maximum of five topic tags per post.

**Soft Deletion**

Users and posts support soft deletion through a `deleted_at` field. This allows records to remain in the database while being excluded from active feed results.

**Partial Unique Index**

The interaction schema uses a partial unique index for LIKE and BOOKMARK interactions. This prevents duplicate toggle interactions for the same user, post, and interaction type.

## 3. Indexing Strategy

Indexes improve query performance by reducing the amount of data PostgreSQL must scan.

Important indexes include:

| Index | Purpose |
|---|---|
| `ix_posts_author_created` | Supports retrieving recent posts from followed authors. |
| `ix_posts_created` | Supports chronological post retrieval. |
| `ix_posts_hub_created` | Supports retrieving posts by category and creation time. |
| `ix_post_topics_topic_post` | Supports topic-based post retrieval. |
| `ix_trending_score` | Supports retrieving posts ordered by trending score. |
| `ix_interactions_user_post_created` | Supports interaction lookups and CLICK rate-cap checks. |
| `seen_posts_pkey` | Supports filtering posts already seen by a user. |

The schema also uses partial indexes where appropriate, particularly for active records and specific interaction types.

## 4. Telemetry Engine

MYLOB uses a separate `telemetry_engine`, implemented through `create_telemetry_engine()` in:

`src/mylob/infrastructure/db.py`

It is configured with:

- `synchronous_commit=off`
- `AUTOCOMMIT`

### Why a Separate Engine?

The EventBus handles asynchronous persistence of telemetry events, including impressions and clicks.

Using a separate telemetry engine reduces transaction and disk synchronization overhead for these high-volume writes. This prevents telemetry persistence from unnecessarily slowing down the main database operations.

The engine is wired into the application through:

`src/mylob/api/container.py`

It is used by:

- `PostgresSeenPostRepository`
- `PostgresInteractionRepository`

The load-test report recorded zero dropped EventBus events during the five-minute test after this optimization.

## 5. EXPLAIN ANALYZE Benchmarks

The database queries were evaluated using:

`EXPLAIN (ANALYZE, BUFFERS)`

The benchmarks were performed against a D2-scale seeded database after running `ANALYZE`.

### Benchmark Results

| Query | Index / Plan Used | Execution Time |
|---|---|---:|
| Followed-author candidates | `ix_posts_author_created` | 7.088 ms |
| Interest match — all hubs | `ix_posts_created` + `post_topics_pkey` | 2.307 ms |
| Interest match — PROJECTS | `ix_posts_hub_created` + `post_topics_pkey` | 3.307 ms |
| Trending posts | `ix_trending_score` | 0.701 ms |
| Seen-post filtering | `seen_posts_pkey` | 0.438 ms |
| E14 CLICK rate-cap | `ix_interactions_user_post_created` | 0.077 ms |

All six benchmark cases were recorded as passing in `REPORT.md`.

### Understanding the Results

- **Followed-author query:** Uses an index to retrieve recent posts from followed users.
- **Interest-match query:** Uses topic and post indexes to find posts matching user interests.
- **Trending query:** Uses the trending score index to retrieve highly ranked posts.
- **Seen-post query:** Uses the primary key of `seen_posts` to efficiently identify previously viewed posts.
- **CLICK rate-cap query:** Uses the interaction index to check recent clicks for a particular user and post.

The actual execution plan depends on data distribution and PostgreSQL's query planner. An intended index does not necessarily have to be selected for every query.

## 6. Database Scale and Load-Test Context

The D2 seed dataset was designed to represent a larger application workload.

| Metric | Seeded Count |
|---|---:|
| Users | 5,000 |
| Posts | 50,000 |
| Post topics | 100,001 |
| Follows | 100,000 |
| User interests | 15,000 |
| Seen posts | 100,000 |
| Interactions | 50,000 |
| Trending posts | 100 |
| Initial database size | 75 MB |

An additional 200 deterministic CLICK interactions were added for index verification.

### Load-Test Results

The report records a five-minute Locust test with 50 concurrent users.

| Endpoint | Before p95 | After p95 |
|---|---:|---:|
| GET `/api/v1/feed` | 790 ms | 150 ms |
| POST `/api/v1/interactions` | 290 ms | 63 ms |

The optimized run recorded a 0% error rate and zero dropped EventBus events.

**Performance note:** The POST interactions p95 result of 63 ms remained 13 ms above the stated 50 ms target. Also, these load-test measurements were recorded before the final SRS alignment changes, so they should be treated as benchmark context rather than a final post-alignment performance guarantee.

## 7. Summary

The MYLOB database combines relational integrity, generated columns, triggers, partial indexes, and targeted indexing to support personalized feed operations.

The separate telemetry engine reduces overhead for high-volume asynchronous event persistence, while EXPLAIN ANALYZE benchmarks help verify that important database queries use efficient execution plans.

Together, these database features support the scalability and performance requirements of the MYLOB Personalized Feed project.