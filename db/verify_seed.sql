-- =============================================================================
-- MYLOB Personalized Feed: D2 Seed Verification
-- Reports row counts for seeded tables and total database size.
--
-- Run with:
-- psql -v ON_ERROR_STOP=1 -U mylob -d mylob -f db/verify_seed.sql
-- =============================================================================

\echo
\echo '=== MYLOB D2 Seed Row Counts ==='

SELECT 'users' AS table_name, COUNT(*) AS row_count FROM users
UNION ALL
SELECT 'topics', COUNT(*) FROM topics
UNION ALL
SELECT 'posts', COUNT(*) FROM posts
UNION ALL
SELECT 'post_topics', COUNT(*) FROM post_topics
UNION ALL
SELECT 'follows', COUNT(*) FROM follows
UNION ALL
SELECT 'user_interests', COUNT(*) FROM user_interests
UNION ALL
SELECT 'seen_posts', COUNT(*) FROM seen_posts
UNION ALL
SELECT 'interactions', COUNT(*) FROM interactions
UNION ALL
SELECT 'trending_posts', COUNT(*) FROM trending_posts
ORDER BY table_name;

\echo
\echo '=== Database Size ==='

SELECT
    current_database() AS database_name,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;