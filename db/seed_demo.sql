-- =============================================================================
-- MYLOB Personalized Feed: Deterministic D2-scale demo seed
-- 5,000 users, 50,000 posts over 30 days (1-3 tags each), 20 follows/user,
-- 3 explicit interests/user, realistic seen_posts, interactions, and trending.
-- Run with: psql -v ON_ERROR_STOP=1 -U mylob -d mylob -f db/seed_demo.sql
-- =============================================================================

BEGIN;

TRUNCATE users, posts, post_topics, user_interests, follows, interactions, seen_posts, trending_posts
    RESTART IDENTITY CASCADE;

INSERT INTO topics (slug, name) VALUES
    ('machine-learning', 'Machine Learning'),
    ('web-development',  'Web Development'),
    ('databases',        'Databases'),
    ('networking',       'Networking'),
    ('cybersecurity',    'Cybersecurity'),
    ('mobile-apps',      'Mobile Apps'),
    ('open-source',      'Open Source'),
    ('career',           'Career and Internships')
ON CONFLICT (slug) DO NOTHING;

-- 1. 5,000 users
INSERT INTO users (email, username, display_name, password_hash, onboarding_completed_at, created_at)
SELECT
    'user' || g || '@mylob.local',
    'user_' || g,
    'User ' || g,
    'scrypt$16384$8$1$MDAwMDAwMDAwMDAwMDAwMA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=',
    now() - interval '30 days',
    now() - interval '30 days'
FROM generate_series(1, 5000) AS g;

-- 2. 50,000 posts spread deterministically over 30 days (43,200 minutes)
INSERT INTO posts (
    author_id, hub_category, title, body, metadata,
    like_count, comment_count, bookmark_count, created_at
)
SELECT
    1 + ((g - 1) * 7 + (g / 100)) % 5000,
    (enum_range(NULL::hub_category))[1 + (g % 8)],
    'Seeded Post #' || g,
    'Deterministic D2 seed body for post ' || g,
    CASE
        WHEN g % 3 = 0 THEN jsonb_build_object(
            'seed', g,
            'hub', ((enum_range(NULL::hub_category))[1 + (g % 8)])::text
        )
        ELSE NULL
    END,
    (g * 3) % 50,
    (g * 5) % 15,
    (g * 7) % 10,
    now() - ((g % 43200) * interval '1 minute')
FROM generate_series(1, 50000) AS g;

-- 3. 1-3 topic tags per post (100,000 rows; 3 is coprime to 8 so tags are distinct)
INSERT INTO post_topics (post_id, topic_id)
SELECT
    p.id,
    1 + ((p.id + k * 3) % 8)
FROM posts p
CROSS JOIN LATERAL generate_series(0, (p.id % 3)) AS k;

-- 4. 20 follows per user (100,000 rows; 1 <= k*23 <= 460 < 5000 guarantees no self-follow)
INSERT INTO follows (follower_id, followee_id, created_at)
SELECT
    u,
    1 + ((u + k * 23 - 1) % 5000),
    now() - interval '15 days'
FROM generate_series(1, 5000) AS u
CROSS JOIN generate_series(1, 20) AS k;

-- 5. 3 explicit interests per user (15,000 rows)
INSERT INTO user_interests (user_id, topic_id, affinity, is_explicit, created_at, updated_at)
SELECT
    u,
    1 + ((u + k * 3) % 8),
    0.600,
    TRUE,
    now() - interval '2 days',
    now() - interval '2 days'
FROM generate_series(1, 5000) AS u
CROSS JOIN generate_series(0, 2) AS k;

-- 6. Seen posts (~20 per user across 0-9 days, exercises seen_posts PK & purge index)
INSERT INTO seen_posts (user_id, post_id, seen_at)
SELECT
    u,
    1 + ((u * 17 + k * 101) % 50000),
    now() - (((u + k) % 10) * interval '1 day')
FROM generate_series(1, 5000) AS u
CROSS JOIN generate_series(1, 20) AS k
ON CONFLICT DO NOTHING;

-- 7. Interactions (~10 per user, exercises ix_interactions_user_post_created)
INSERT INTO interactions (user_id, post_id, type, created_at)
SELECT
    u,
    1 + ((u * 13 + k * 53) % 50000),
    CASE k % 5
        WHEN 0 THEN 'LIKE'::interaction_type
        WHEN 1 THEN 'CLICK'::interaction_type
        WHEN 2 THEN 'IMPRESSION'::interaction_type
        WHEN 3 THEN 'COMMENT'::interaction_type
        ELSE 'BOOKMARK'::interaction_type
    END,
    now() - ((k * 2) * interval '1 minute')
FROM generate_series(1, 5000) AS u
CROSS JOIN generate_series(1, 10) AS k
ON CONFLICT DO NOTHING;

-- Hot-post click cluster on post_id=1 so E14 count_since uses ix_interactions_user_post_created
INSERT INTO interactions (user_id, post_id, type, created_at)
SELECT u, 1, 'CLICK'::interaction_type, now() - ((u % 20) * interval '1 minute')
FROM generate_series(1, 200) AS u;

-- 8. Trending posts (top 100 from last 72h, matching PostgresTrendingRepository.refresh)
INSERT INTO trending_posts (post_id, trend_score, computed_at)
SELECT
    p.id,
    p.engagement_raw * power(0.5, extract(epoch FROM (now() - p.created_at)) / 86400.0),
    now()
FROM posts p
JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL
WHERE p.deleted_at IS NULL
  AND p.created_at >= now() - make_interval(hours => 72)
ORDER BY 2 DESC, p.created_at DESC
LIMIT 100;

COMMIT;

ANALYZE;
