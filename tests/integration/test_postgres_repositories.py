
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from mylob.domain.model.entities import NewPost
from mylob.domain.model.enums import HubCategory, InteractionType
from mylob.domain.ports.repositories import DuplicateAccountError
from mylob.infrastructure.postgres.account_repositories import (
    PostgresTopicRepository,
    PostgresUserRepository,
)
from mylob.infrastructure.postgres.follow_repository import PostgresFollowRepository
from mylob.infrastructure.postgres.interaction_repository import PostgresInteractionRepository
from mylob.infrastructure.postgres.post_repository import PostgresPostRepository
from mylob.infrastructure.postgres.seen_post_repository import PostgresSeenPostRepository
from mylob.infrastructure.postgres.trending_repository import PostgresTrendingRepository
from mylob.infrastructure.postgres.user_interest_repository import PostgresUserInterestRepository


def _create_user(users: PostgresUserRepository, idx: int) -> int:
    return users.add(f"u{idx}@example.com", f"user_{idx}", f"User {idx}", "hash").id


def _soft_delete_user(engine: Engine, user_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE users SET deleted_at = now() WHERE id = :id"), {"id": user_id})


def _soft_delete_post(engine: Engine, post_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE posts SET deleted_at = now() WHERE id = :id"), {"id": post_id})


def _set_post_created_at(engine: Engine, post_id: int, created_at: datetime) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE posts SET created_at = :ts WHERE id = :id"),
            {"id": post_id, "ts": created_at},
        )


class TestPostgresUserAndTopicRepositories:
    def test_user_add_lookup_duplicate_and_soft_delete_FR13(
        self, clean_db: Engine, user_repo: PostgresUserRepository
    ) -> None:
        u = user_repo.add("Musa@Example.com", "musa_1", "Musa", "scrypt$hash")
        assert u.id > 0
        assert u.onboarding_completed is False

        assert user_repo.get_by_email("musa@example.com").id == u.id
        assert user_repo.get_by_id(u.id).username == "musa_1"

        with pytest.raises(DuplicateAccountError):
            user_repo.add("MUSA@example.com", "other_user", "Other", "hash")
        with pytest.raises(DuplicateAccountError):
            user_repo.add("other@example.com", "MUSA_1", "Other", "hash")

        t1 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
        user_repo.mark_onboarded(u.id, t1)
        user_repo.mark_onboarded(u.id, t2)
        assert user_repo.get_by_id(u.id).onboarding_completed is True

        _soft_delete_user(clean_db, u.id)
        assert user_repo.get_by_id(u.id) is None
        assert user_repo.get_by_email("musa@example.com") is None

    def test_topic_list_active_and_any_ids_FR03(
        self, clean_db: Engine, topic_repo: PostgresTopicRepository
    ) -> None:
        topics = topic_repo.list_active()
        assert len(topics) == 8
        assert [t.name for t in topics] == sorted(t.name for t in topics)

        with clean_db.begin() as conn:
            conn.execute(text("UPDATE topics SET is_active = false WHERE id = 1"))

        assert topic_repo.active_ids_among(frozenset()) == frozenset()
        assert topic_repo.active_ids_among(frozenset({1, 2, 3, 999})) == frozenset({2, 3})


class TestPostgresFollowRepository:
    def test_follow_idempotent_unfollow_and_no_self_follow_FR05_NFR08(
        self, clean_db: Engine, user_repo: PostgresUserRepository, follow_repo: PostgresFollowRepository
    ) -> None:
        u1 = _create_user(user_repo, 1)
        u2 = _create_user(user_repo, 2)
        u3 = _create_user(user_repo, 3)

        follow_repo.follow(u1, u2)
        follow_repo.follow(u1, u2)
        follow_repo.follow(u1, u3)
        assert follow_repo.get_followee_ids(u1) == frozenset({u2, u3})

        follow_repo.unfollow(u1, u2)
        follow_repo.unfollow(u1, u2)
        assert follow_repo.get_followee_ids(u1) == frozenset({u3})

        with pytest.raises(IntegrityError):
            follow_repo.follow(u1, u1)


class TestPostgresPostRepository:
    def test_add_metadata_jsonb_roundtrip_and_5_tag_trigger_FR07_FR08(
        self, clean_db: Engine, user_repo: PostgresUserRepository, post_repo: PostgresPostRepository
    ) -> None:
        u = _create_user(user_repo, 1)
        meta = {"repo": "https://github.com/mylob", "stars": 42, "nested": {"ok": True}}
        created = post_repo.add(
            NewPost(
                author_id=u,
                hub_category=HubCategory.PROJECTS,
                title="JSONB Roundtrip",
                body="Body text",
                topic_ids=frozenset({1, 2, 3, 4, 5}),
                metadata=meta,
            )
        )
        rows = post_repo.find_by_ids([created.id])
        assert len(rows) == 1
        assert rows[0].hub_category is HubCategory.PROJECTS
        assert rows[0].tag_ids == frozenset({1, 2, 3, 4, 5})
        assert rows[0].metadata == meta

        empty_meta_post = post_repo.add(
            NewPost(u, HubCategory.COURSES, "No Meta", "Body", frozenset(), None)
        )
        assert post_repo.find_by_ids([empty_meta_post.id])[0].metadata is None

        # 6th tag rejected by DB trigger trg_post_topics_max_tags
        with pytest.raises(IntegrityError, match="at most 5 topic tags"):
            post_repo.add(
                NewPost(
                    author_id=u,
                    hub_category=HubCategory.PROJECTS,
                    title="Too Many Tags",
                    body="Body",
                    topic_ids=frozenset({1, 2, 3, 4, 5, 6}),
                )
            )

    def test_candidate_queries_exclude_own_and_soft_deleted_FR09_FR13_E17(
        self, clean_db: Engine, user_repo: PostgresUserRepository, post_repo: PostgresPostRepository
    ) -> None:
        me = _create_user(user_repo, 1)
        alice = _create_user(user_repo, 2)
        deleted_author = _create_user(user_repo, 3)

        own_post = post_repo.add(NewPost(me, HubCategory.PROJECTS, "Own", "B", frozenset({1})))
        active_post = post_repo.add(NewPost(alice, HubCategory.PROJECTS, "Alice Proj", "B", frozenset({1, 2})))
        other_hub = post_repo.add(NewPost(alice, HubCategory.COURSES, "Alice Course", "B", frozenset({1})))
        old_post = post_repo.add(NewPost(alice, HubCategory.PROJECTS, "Old", "B", frozenset({1})))
        deleted_post = post_repo.add(NewPost(alice, HubCategory.PROJECTS, "Deleted", "B", frozenset({1})))
        by_deleted_author = post_repo.add(
            NewPost(deleted_author, HubCategory.PROJECTS, "Ghost", "B", frozenset({1}))
        )

        now = datetime.now(timezone.utc)
        _set_post_created_at(clean_db, old_post.id, now - timedelta(days=20))
        _soft_delete_post(clean_db, deleted_post.id)
        _soft_delete_user(clean_db, deleted_author)

        since = now - timedelta(days=14)

        # Empty author/topic sets never crash SQL array binding
        assert post_repo.find_by_followed_authors(me, frozenset(), since, 10, None) == []
        assert post_repo.find_by_topics(me, frozenset(), since, 10, None) == []
        assert post_repo.find_by_ids([]) == []
        assert post_repo.filter_active_ids([]) == []

        followed_all = post_repo.find_by_followed_authors(
            me, frozenset({me, alice, deleted_author}), since, 10, None
        )
        assert {p.post_id for p in followed_all} == {active_post.id, other_hub.id}

        followed_proj = post_repo.find_by_followed_authors(
            me, frozenset({alice, deleted_author}), since, 10, HubCategory.PROJECTS
        )
        assert [p.post_id for p in followed_proj] == [active_post.id]

        topic_matches = post_repo.find_by_topics(me, frozenset({1, 2}), since, 10, HubCategory.PROJECTS)
        assert [p.post_id for p in topic_matches] == [active_post.id]

        assert set(
            post_repo.filter_active_ids(
                [own_post.id, active_post.id, deleted_post.id, by_deleted_author.id]
            )
        ) == {own_post.id, active_post.id}

    def test_find_newest_per_hub_lateral_and_counters_FR20_FR30(
        self, clean_db: Engine, user_repo: PostgresUserRepository, post_repo: PostgresPostRepository
    ) -> None:
        me = _create_user(user_repo, 1)
        alice = _create_user(user_repo, 2)
        ghost = _create_user(user_repo, 3)

        p1 = post_repo.add(NewPost(alice, HubCategory.PROJECTS, "P1", "B", frozenset({1}))).id
        p2 = post_repo.add(NewPost(alice, HubCategory.PROJECTS, "P2", "B", frozenset({1}))).id
        p3 = post_repo.add(NewPost(alice, HubCategory.PROJECTS, "P3", "B", frozenset({1}))).id
        p_stale = post_repo.add(NewPost(alice, HubCategory.COURSES, "Old Course", "B", frozenset({2}))).id
        c1 = post_repo.add(NewPost(alice, HubCategory.COURSES, "C1", "B", frozenset({2}))).id
        own = post_repo.add(NewPost(me, HubCategory.GROUPS, "Own", "B", frozenset({2}))).id
        ghost_post = post_repo.add(NewPost(ghost, HubCategory.GROUPS, "Ghost", "B", frozenset({2}))).id
        _soft_delete_user(clean_db, ghost)

        now = datetime.now(timezone.utc)
        _set_post_created_at(clean_db, p1, now - timedelta(hours=3))
        _set_post_created_at(clean_db, p2, now - timedelta(hours=2))
        _set_post_created_at(clean_db, p3, now - timedelta(hours=1))
        _set_post_created_at(clean_db, p_stale, now - timedelta(days=20))

        newest = post_repo.find_newest_per_hub(me, per_hub=2)
        newest_ids = [p.post_id for p in newest]
        assert p3 in newest_ids and p2 in newest_ids
        assert p1 not in newest_ids
        assert p_stale not in newest_ids
        assert c1 in newest_ids
        assert own not in newest_ids
        assert ghost_post not in newest_ids

        post_repo.adjust_counter(p3, InteractionType.LIKE, 2)
        post_repo.adjust_counter(p3, InteractionType.COMMENT, 1)
        post_repo.adjust_counter(p3, InteractionType.BOOKMARK, 1)
        post_repo.adjust_counter(p3, InteractionType.LIKE, -10)  # floored at 0

        loaded = post_repo.find_by_ids([p3])[0]
        assert loaded.like_count == 0
        assert loaded.comment_count == 1
        assert loaded.bookmark_count == 1
        assert loaded.engagement_raw == 5  # 0 + 2*1 + 3*1
        with clean_db.begin() as conn:
            db_raw = conn.execute(
                text("SELECT engagement_raw FROM posts WHERE id = :id"), {"id": p3}
            ).scalar_one()
        assert db_raw == 5
        assert post_repo.get_topic_ids(p3) == frozenset({1})


class TestPostgresUserInterestRepository:
    def test_replace_explicit_and_save_affinity_FR01_FR02_FR28_E15(
        self, clean_db: Engine, user_repo: PostgresUserRepository, interest_repo: PostgresUserInterestRepository
    ) -> None:
        u = _create_user(user_repo, 1)
        ts = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

        # Pre-existing implicit affinity: one low (0.25), one high (0.85)
        interest_repo.save_affinity(u, 2, 0.25, ts)
        interest_repo.save_affinity(u, 3, 0.85, ts)

        # Replace explicit with {1, 2, 3}: 1->0.6, 2->max(0.25,0.6)=0.6, 3->max(0.85,0.6)=0.85
        interest_repo.replace_explicit(u, frozenset({1, 2, 3}), 0.6)
        by_topic = {i.topic_id: i for i in interest_repo.get_interests(u)}
        assert by_topic[1].affinity == pytest.approx(0.6)
        assert by_topic[1].is_explicit is True
        assert by_topic[2].affinity == pytest.approx(0.6)
        assert by_topic[2].is_explicit is True
        assert by_topic[3].affinity == pytest.approx(0.85)
        assert by_topic[3].is_explicit is True

        # Remove topic 1 -> preserves affinity (0.6) with is_explicit=False so it may decay (FR-01)
        interest_repo.replace_explicit(u, frozenset({2, 3, 4}), 0.6)
        by_topic = {i.topic_id: i for i in interest_repo.get_interests(u)}
        assert by_topic[1].affinity == pytest.approx(0.6)
        assert by_topic[1].is_explicit is False
        assert by_topic[4].affinity == pytest.approx(0.6)
        assert by_topic[4].is_explicit is True

        # save_affinity must not flip is_explicit on existing explicit row
        interest_repo.save_affinity(u, 2, 0.72, ts + timedelta(hours=1))
        by_topic = {i.topic_id: i for i in interest_repo.get_interests(u)}
        assert by_topic[2].is_explicit is True
        assert by_topic[2].affinity == pytest.approx(0.72)

        # Empty replace_explicit must not crash SQL array cast and preserves affinities
        interest_repo.replace_explicit(u, frozenset(), 0.6)
        by_topic = {i.topic_id: i for i in interest_repo.get_interests(u)}
        assert all(not i.is_explicit for i in by_topic.values())
        assert by_topic[2].affinity == pytest.approx(0.72)


class TestPostgresInteractionSeenAndTrendingRepositories:
    def test_partial_unique_index_idempotency_and_count_since_FR25_E14(
        self,
        clean_db: Engine,
        user_repo: PostgresUserRepository,
        post_repo: PostgresPostRepository,
        interaction_repo: PostgresInteractionRepository,
    ) -> None:
        u = _create_user(user_repo, 1)
        author = _create_user(user_repo, 2)
        p = post_repo.add(NewPost(author, HubCategory.PROJECTS, "T", "B", frozenset({1}))).id
        t0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

        # LIKE and BOOKMARK obey partial unique index ON CONFLICT ... WHERE type IN ('LIKE','BOOKMARK')
        assert interaction_repo.add_if_absent(u, p, InteractionType.LIKE, t0) is True
        assert interaction_repo.add_if_absent(u, p, InteractionType.LIKE, t0) is False
        assert interaction_repo.add_if_absent(u, p, InteractionType.BOOKMARK, t0) is True
        assert interaction_repo.add_if_absent(u, p, InteractionType.BOOKMARK, t0) is False

        # Removing re-enables LIKE
        assert interaction_repo.remove(u, p, InteractionType.LIKE) is True
        assert interaction_repo.remove(u, p, InteractionType.LIKE) is False
        assert interaction_repo.add_if_absent(u, p, InteractionType.LIKE, t0) is True

        # CLICK / IMPRESSION / COMMENT may repeat freely
        assert interaction_repo.add_if_absent(u, p, InteractionType.CLICK, t0) is True
        assert (
            interaction_repo.add_if_absent(u, p, InteractionType.CLICK, t0 + timedelta(minutes=5))
            is True
        )
        assert interaction_repo.add_if_absent(u, p, InteractionType.IMPRESSION, t0) is True
        assert interaction_repo.add_if_absent(u, p, InteractionType.IMPRESSION, t0) is True
        assert interaction_repo.add_if_absent(u, p, InteractionType.COMMENT, t0) is True
        assert interaction_repo.add_if_absent(u, p, InteractionType.COMMENT, t0) is True

        # count_since is half-open: [since, before)
        assert (
            interaction_repo.count_since(
                u, p, InteractionType.CLICK, t0 - timedelta(minutes=1), t0 + timedelta(minutes=5)
            )
            == 1
        )
        assert (
            interaction_repo.count_since(
                u, p, InteractionType.CLICK, t0, t0 + timedelta(minutes=6)
            )
            == 2
        )

    def test_seen_post_upsert_filter_and_purge_FR17_NFR03(
        self,
        clean_db: Engine,
        user_repo: PostgresUserRepository,
        post_repo: PostgresPostRepository,
        seen_repo: PostgresSeenPostRepository,
    ) -> None:
        u = _create_user(user_repo, 1)
        author = _create_user(user_repo, 2)
        p1 = post_repo.add(NewPost(author, HubCategory.PROJECTS, "P1", "B", frozenset())).id
        p2 = post_repo.add(NewPost(author, HubCategory.PROJECTS, "P2", "B", frozenset())).id
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

        seen_repo.mark_seen(u, p1, now - timedelta(days=10))
        seen_repo.mark_seen(u, p2, now - timedelta(days=2))
        seen_repo.mark_seen(u, p2, now - timedelta(days=1))  # upsert updates seen_at

        assert seen_repo.filter_seen(u, [], now - timedelta(days=7)) == frozenset()
        assert seen_repo.filter_seen(u, [p1, p2], now - timedelta(days=7)) == frozenset({p2})

        purged = seen_repo.purge_older_than(now - timedelta(days=7))
        assert purged == 1
        assert seen_repo.filter_seen(u, [p1, p2], now - timedelta(days=30)) == frozenset({p2})

    def test_trending_refresh_top_hub_and_soft_delete_FR31_E17(
        self,
        clean_db: Engine,
        user_repo: PostgresUserRepository,
        post_repo: PostgresPostRepository,
        trending_repo: PostgresTrendingRepository,
    ) -> None:
        a1 = _create_user(user_repo, 1)
        a2 = _create_user(user_repo, 2)

        p_hot = post_repo.add(
            NewPost(a1, HubCategory.PROJECTS, "Hot", "B", frozenset({1}))
        ).id
        p_course = post_repo.add(
            NewPost(a1, HubCategory.COURSES, "Course", "B", frozenset({2}))
        ).id
        p_old = post_repo.add(
            NewPost(a1, HubCategory.PROJECTS, "Old", "B", frozenset({1}))
        ).id
        p_ghost = post_repo.add(
            NewPost(a2, HubCategory.PROJECTS, "Ghost", "B", frozenset({1}))
        ).id

        # New post inside the 72-hour window
        p_boundary = post_repo.add(
            NewPost(a1, HubCategory.PROJECTS, "Boundary", "B", frozenset({1}))
        ).id

        post_repo.adjust_counter(p_hot, InteractionType.BOOKMARK, 10)       # raw = 30
        post_repo.adjust_counter(p_course, InteractionType.LIKE, 5)         # raw = 5
        post_repo.adjust_counter(p_old, InteractionType.BOOKMARK, 50)       # raw = 150
        post_repo.adjust_counter(p_ghost, InteractionType.BOOKMARK, 20)     # raw = 60
        post_repo.adjust_counter(p_boundary, InteractionType.LIKE, 8)       # raw = 8

        now = datetime.now(timezone.utc)

        # Older than 72 hours: must be excluded
        _set_post_created_at(clean_db, p_old, now - timedelta(hours=80))

        # Inside the 72-hour window: must be included
        _set_post_created_at(clean_db, p_boundary, now - timedelta(hours=71))

        trending_repo.refresh(window_hours=72, top_n=100)

      # Results must be ordered by engagement_raw DESC.
        # p_old has the highest engagement but is excluded because it is too old.
        top_all = trending_repo.top(10, None)
        assert [c.post_id for c in top_all] == [
            p_ghost,       # raw = 60
            p_hot,         # raw = 30
            p_boundary,    # raw = 8
            p_course,      # raw = 5
        ]

        top_courses = trending_repo.top(10, HubCategory.COURSES)
        assert [c.post_id for c in top_courses] == [p_course]

        # Soft-deleting post/author after refresh hides them from top() immediately
        _soft_delete_post(clean_db, p_hot)
        _soft_delete_user(clean_db, a2)

        assert [c.post_id for c in trending_repo.top(10, None)] == [
            p_boundary,
            p_course,
        ]
