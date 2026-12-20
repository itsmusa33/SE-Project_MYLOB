-- =============================================================================
-- MYLOB: NFR-03 EXPLAIN ANALYZE verification script
-- PostgreSQL 14+
--
-- Purpose:
-- Run the five canonical feed and interaction queries with EXPLAIN ANALYZE
-- to inspect their execution plans and index usage.
--
-- Before running:
-- Replace the sample user ID (1) and post ID (1) with valid IDs
-- from your database. Replace the candidate IDs with valid post IDs.
--
-- Run from the project root:
-- psql -v ON_ERROR_STOP=1 -f db/explain_check.sql
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. Followed-author candidates
-- Expected indexes: ix_posts_author_created, follows primary key
-- Requirements: FR-10a, FR-12, NFR-03
-- -----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS)
SELECT p.id
FROM follows f
JOIN posts p ON p.author_id = f.followee_id
JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL
WHERE f.follower_id = 1
  AND p.deleted_at IS NULL
  AND p.created_at >= now() - interval '14 days'
ORDER BY p.created_at DESC
LIMIT 300;


-- -----------------------------------------------------------------------------
-- 2. Interest-match candidates
-- Expected indexes: user_interests primary key, ix_post_topics_topic_post
-- Requirements: FR-10b, FR-12, NFR-03
-- -----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS)
SELECT p.id
FROM user_interests ui
JOIN post_topics pt ON pt.topic_id = ui.topic_id
JOIN posts p        ON p.id = pt.post_id
JOIN users u        ON u.id = p.author_id AND u.deleted_at IS NULL
WHERE ui.user_id = 1
  AND ui.affinity > 0
  AND p.deleted_at IS NULL
  AND p.created_at >= now() - interval '14 days'
  AND p.author_id <> 1
GROUP BY p.id, p.created_at
ORDER BY p.created_at DESC
LIMIT 300;


-- -----------------------------------------------------------------------------
-- 3. Trending candidates
-- Expected index: ix_trending_score
-- Requirements: FR-12, FR-31, NFR-03
-- -----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS)
SELECT t.post_id
FROM trending_posts t
JOIN posts p ON p.id = t.post_id AND p.deleted_at IS NULL
JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL
ORDER BY t.trend_score DESC
LIMIT 100;


-- -----------------------------------------------------------------------------
-- 4. E14 CLICK rate-cap check (10-minute window)
-- Expected index: ix_interactions_user_post_created
-- Requirement: E14, NFR-03
-- -----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*)
FROM interactions
WHERE user_id = 1
  AND post_id = 1
  AND type = 'CLICK'
  AND created_at >= now() - interval '10 minutes'
  AND created_at < now();


-- -----------------------------------------------------------------------------
-- 5. Seen-post filter (7-day window)
-- Expected index: seen_posts primary key (user_id, post_id)
-- Requirement: FR-17, NFR-03
-- -----------------------------------------------------------------------------

EXPLAIN (ANALYZE, BUFFERS)
SELECT c.id
FROM unnest(ARRAY[1, 2, 3]::bigint[]) AS c(id)
WHERE NOT EXISTS (
    SELECT 1
    FROM seen_posts s
    WHERE s.user_id = 1
      AND s.post_id = c.id
      AND s.seen_at >= now() - interval '7 days'
);