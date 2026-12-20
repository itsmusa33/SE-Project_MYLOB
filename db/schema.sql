-- =============================================================================
-- MYLOB Personalized Feed: PostgreSQL schema (SRS v1.0)
-- Target: PostgreSQL 14+. Scale target: 5,000 users, 50,000 posts.
-- Run with: psql -v ON_ERROR_STOP=1 -f mylob_schema.sql
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- 1. ENUM TYPES
-- -----------------------------------------------------------------------------
CREATE TYPE hub_category AS ENUM (
    'ACHIEVEMENTS',
    'GROUPS',
    'COLLABORATIONS',
    'COURSES',
    'PROJECTS',
    'COMMUNITY_DISCUSSIONS',
    'QUESTIONS_PROBLEMS',
    'EVENTS_WORKSHOPS'
);                                                          -- FR-07

CREATE TYPE interaction_type AS ENUM (
    'IMPRESSION', 'CLICK', 'LIKE', 'COMMENT', 'BOOKMARK'
);                                                          -- FR-25

-- -----------------------------------------------------------------------------
-- 2. SHARED TRIGGER FUNCTIONS
-- -----------------------------------------------------------------------------
CREATE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- 3. TABLES
-- -----------------------------------------------------------------------------

-- 3.1 users: identity + credentials for JWT login. Soft delete via deleted_at.
CREATE TABLE users (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email                   VARCHAR(255) NOT NULL,
    username                VARCHAR(50)  NOT NULL,
    display_name            VARCHAR(100) NOT NULL,
    password_hash           VARCHAR(255) NOT NULL,
    onboarding_completed_at TIMESTAMPTZ,                    -- NULL until FR-01 done
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT now(),
    deleted_at              TIMESTAMPTZ,                    -- FR-13 (inactive author)
    CONSTRAINT ck_users_email_format CHECK (position('@' IN email) > 1),
    CONSTRAINT ck_users_username_len CHECK (char_length(username) >= 3)
);
CREATE UNIQUE INDEX uq_users_email_lower    ON users (lower(email));
CREATE UNIQUE INDEX uq_users_username_lower ON users (lower(username));
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 3.2 topics: predefined catalog (FR-03)
CREATE TABLE topics (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug       VARCHAR(60)  NOT NULL,
    name       VARCHAR(100) NOT NULL,
    is_active  BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT uq_topics_slug UNIQUE (slug),
    CONSTRAINT uq_topics_name UNIQUE (name),
    CONSTRAINT ck_topics_slug_format CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$')
);

-- 3.3 user_interests: user-topic affinity (hybrid model, FR-01/02/04/28/29)
--     is_explicit = TRUE  -> selected at onboarding / profile edit
--     is_explicit = FALSE -> learned implicitly by the AffinityUpdater observer
--     updated_at doubles as "last interaction time" for lazy decay (FR-29).
CREATE TABLE user_interests (
    user_id     BIGINT        NOT NULL REFERENCES users (id)  ON DELETE CASCADE,
    topic_id    INTEGER       NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    affinity    NUMERIC(4, 3) NOT NULL DEFAULT 0.600,
    is_explicit BOOLEAN       NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ   NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, topic_id),
    CONSTRAINT ck_user_interests_affinity_range
        CHECK (affinity >= 0.000 AND affinity <= 1.000)     -- FR-04
);
CREATE INDEX ix_user_interests_topic ON user_interests (topic_id, user_id);

-- 3.4 follows: directed social graph (FR-05)
CREATE TABLE follows (
    follower_id BIGINT      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    followee_id BIGINT      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (follower_id, followee_id),                 -- idempotent follow
    CONSTRAINT ck_follows_no_self_follow CHECK (follower_id <> followee_id)
);
CREATE INDEX ix_follows_followee ON follows (followee_id, follower_id);

-- 3.5 posts: single entity for all 8 hubs (decision D4)
CREATE TABLE posts (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    author_id      BIGINT       NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    hub_category   hub_category NOT NULL,                   -- FR-07
    title          VARCHAR(200) NOT NULL,
    body           TEXT         NOT NULL,
    metadata       JSONB,                                   -- FR-08: optional, hub-specific
    like_count     INTEGER      NOT NULL DEFAULT 0,
    comment_count  INTEGER      NOT NULL DEFAULT 0,
    bookmark_count INTEGER      NOT NULL DEFAULT 0,
    -- FR-30, FR-31: Raw engagement score used by feed scoring and trending.
-- The score is calculated automatically from likes, comments, and bookmarks.
-- STORED materializes the calculated value in the database, avoiding
-- repeated calculation whenever the score is retrieved.
-- PostgreSQL automatically updates it when its source counters change.
engagement_raw INTEGER GENERATED ALWAYS AS
    (like_count + 2 * comment_count + 3 * bookmark_count) STORED,
    engagement_raw INTEGER GENERATED ALWAYS AS
        (like_count + 2 * comment_count + 3 * bookmark_count) STORED,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    deleted_at     TIMESTAMPTZ,                             -- FR-13 / E17 soft delete
    CONSTRAINT ck_posts_counters_non_negative
        CHECK (like_count >= 0 AND comment_count >= 0 AND bookmark_count >= 0),  -- FR-30
    CONSTRAINT ck_posts_metadata_is_object
        CHECK (metadata IS NULL OR jsonb_typeof(metadata) = 'object')
);
CREATE TRIGGER trg_posts_updated_at
    BEFORE UPDATE ON posts FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Candidate-generation indexes (NFR-03). Partial: soft-deleted rows never indexed.
-- (a) followed-author source (FR-10a)
CREATE INDEX ix_posts_author_created
    ON posts (author_id, created_at DESC) WHERE deleted_at IS NULL;
-- (c) trending refresh window + 14-day recency bound (FR-12, FR-31)
CREATE INDEX ix_posts_created
    ON posts (created_at DESC) WHERE deleted_at IS NULL;
-- hub feed (FR-09) and cold-start per-hub newest posts (FR-20)
CREATE INDEX ix_posts_hub_created
    ON posts (hub_category, created_at DESC) WHERE deleted_at IS NULL;

-- 3.6 post_topics: post-to-topic tags, 0..5 per post (FR-08)
CREATE TABLE post_topics (
    post_id  BIGINT  NOT NULL REFERENCES posts (id)  ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics (id) ON DELETE RESTRICT,
    PRIMARY KEY (post_id, topic_id)
);
-- (b) interest-match source (FR-10b): newest posts per topic via descending post_id
--     (identity ids grow with created_at, so this avoids a sort on large topics)
CREATE INDEX ix_post_topics_topic_post ON post_topics (topic_id, post_id DESC);

-- FR-08: Enforces the maximum of 5 topic tags per post.
-- A normal application-level count check could fail when multiple
-- transactions insert tags concurrently.
-- FOR UPDATE locks the parent post row, serializing concurrent inserts.
-- This ensures each transaction checks the latest tag count before insertion.
-- The trigger raises a check_violation if the post already has 5 tags.
CREATE FUNCTION enforce_max_post_tags() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    PERFORM 1 FROM posts WHERE id = NEW.post_id FOR UPDATE;
    IF (SELECT count(*) FROM post_topics WHERE post_id = NEW.post_id) >= 5 THEN
        RAISE EXCEPTION 'A post may have at most 5 topic tags (post_id=%)', NEW.post_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_post_topics_max_tags
    BEFORE INSERT ON post_topics FOR EACH ROW EXECUTE FUNCTION enforce_max_post_tags();

-- 3.7 interactions: append-only telemetry log (FR-25..28)
CREATE TABLE interactions (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT           NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    post_id    BIGINT           NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    type       interaction_type NOT NULL,
    created_at TIMESTAMPTZ      NOT NULL DEFAULT now()
);
-- FR-25, FR-30, E14: Ensures LIKE and BOOKMARK actions are idempotent.
-- The unique key prevents the same user from creating duplicate LIKE
-- or BOOKMARK records for the same post.
-- The partial index applies only to LIKE and BOOKMARK interactions,
-- allowing CLICK, IMPRESSION and COMMENT events to occur repeatedly.
-- Removing a LIKE or BOOKMARK row allows the user to perform that action again.
CREATE UNIQUE INDEX uq_interactions_like_bookmark
    ON interactions (user_id, post_id, type)
    WHERE type IN ('LIKE', 'BOOKMARK');
-- Per-user history (affinity audits, cold-start detection FR-20)
CREATE INDEX ix_interactions_user_created ON interactions (user_id, created_at DESC);
-- E14: AffinityUpdater's 10-minute CLICK rate-cap check
-- (InteractionRepository.count_since(user_id, post_id, type, since, before))
-- becomes a pure index range scan on (user_id, post_id) ordered by created_at.
CREATE INDEX ix_interactions_user_post_created
    ON interactions (user_id, post_id, created_at DESC);
-- Per-post engagement rebuilds and trending recomputation (FR-30, FR-31)
CREATE INDEX ix_interactions_post_type ON interactions (post_id, type);

-- 3.8 seen_posts: 7-day seen filter (FR-17). One row per (user, post); the
--     SeenTracker upserts seen_at on conflict.
CREATE TABLE seen_posts (
    user_id BIGINT      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    post_id BIGINT      NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, post_id)                           -- anti-join lookup
);
-- Supports the periodic purge of rows older than the 7-day window.
CREATE INDEX ix_seen_posts_seen_at ON seen_posts (seen_at);

-- 3.9 trending_posts: cache table rewritten every 10 minutes (FR-31)
CREATE TABLE trending_posts (
    post_id     BIGINT        PRIMARY KEY REFERENCES posts (id) ON DELETE CASCADE,
    trend_score NUMERIC(12,4) NOT NULL,
    computed_at TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT ck_trending_score_non_negative CHECK (trend_score >= 0)
);
CREATE INDEX ix_trending_score ON trending_posts (trend_score DESC);

-- -----------------------------------------------------------------------------
-- 4. SAMPLE TOPIC CATALOG (replace with the team's real catalog)
-- -----------------------------------------------------------------------------
INSERT INTO topics (slug, name) VALUES
    ('machine-learning', 'Machine Learning'),
    ('web-development',  'Web Development'),
    ('databases',        'Databases'),
    ('networking',       'Networking'),
    ('cybersecurity',    'Cybersecurity'),
    ('mobile-apps',      'Mobile Apps'),
    ('open-source',      'Open Source'),
    ('career',           'Career and Internships');

COMMIT;

-- =============================================================================
-- 5. NFR-03 VERIFICATION QUERIES (run EXPLAIN ANALYZE on each; expect index scans)
-- Replace :uid with a real user id. Each source is bounded (FR-12).
-- =============================================================================
-- (a) Followed-author candidates   -> ix_posts_author_created, follows PK
-- SELECT p.id
-- FROM follows f
-- JOIN posts p ON p.author_id = f.followee_id
-- JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL
-- WHERE f.follower_id = :uid
--   AND p.deleted_at IS NULL
--   AND p.created_at >= now() - interval '14 days'
-- ORDER BY p.created_at DESC
-- LIMIT 300;
--
-- (b) Interest-match candidates    -> user_interests PK, ix_post_topics_topic_post
-- SELECT p.id
-- FROM user_interests ui
-- JOIN post_topics pt ON pt.topic_id = ui.topic_id
-- JOIN posts p        ON p.id = pt.post_id
-- JOIN users u        ON u.id = p.author_id AND u.deleted_at IS NULL
-- WHERE ui.user_id = :uid AND ui.affinity > 0
--   AND p.deleted_at IS NULL
--   AND p.created_at >= now() - interval '14 days'
--   AND p.author_id <> :uid
-- GROUP BY p.id, p.created_at
-- ORDER BY p.created_at DESC
-- LIMIT 300;
--
-- (c) Trending candidates          -> ix_trending_score
-- SELECT t.post_id
-- FROM trending_posts t
-- JOIN posts p ON p.id = t.post_id AND p.deleted_at IS NULL
-- JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL
-- ORDER BY t.trend_score DESC
-- LIMIT 100;
--
-- E14 CLICK rate-cap (10 minutes)  -> ix_interactions_user_post_created
-- SELECT count(*) FROM interactions
-- WHERE user_id = :uid AND post_id = :pid AND type = 'CLICK'
--   AND created_at >= :event_time - interval '10 minutes'
--   AND created_at <  :event_time;     -- excludes the event's own row
--
-- Seen filter (FR-17), batched anti-join over the candidate id array:
-- SELECT c.id FROM unnest(:candidate_ids::bigint[]) AS c(id)
-- WHERE NOT EXISTS (
--   SELECT 1 FROM seen_posts s
--   WHERE s.user_id = :uid AND s.post_id = c.id
--     AND s.seen_at >= now() - interval '7 days');
