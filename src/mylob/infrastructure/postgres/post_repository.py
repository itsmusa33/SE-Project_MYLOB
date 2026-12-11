from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from sqlalchemy import Engine, text

from mylob.domain.model.entities import CreatedPost, NewPost
from mylob.domain.model.enums import HubCategory, InteractionType
from mylob.domain.model.values import PostCandidate
from mylob.domain.ports.repositories import PostRepository
from ._rows import ACTIVE_AUTHOR_JOIN, CANDIDATE_COLUMNS, to_candidate

_COUNTER_COLUMN = {  # fixed whitelist: the only identifiers ever interpolated into SQL
    InteractionType.LIKE: "like_count",
    InteractionType.COMMENT: "comment_count",
    InteractionType.BOOKMARK: "bookmark_count",
}


class PostgresPostRepository(PostRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def _candidates(self, sql: str, params: dict) -> list[PostCandidate]:
        with self._engine.begin() as conn:
            return [to_candidate(r) for r in conn.execute(text(sql), params)]

    @staticmethod
    def _hub_clause(hub: Optional[HubCategory], params: dict) -> str:
        if hub is None:
            return ""
        params["hub"] = hub.value
        return "AND p.hub_category = CAST(:hub AS hub_category)"

    def find_by_followed_authors(self, user_id, author_ids, since, limit, hub_filter):
        if not author_ids:
            return []
        params = {"user_id": user_id, "author_ids": list(author_ids), "since": since, "limit": limit}
        hub = self._hub_clause(hub_filter, params)
        return self._candidates(f"""
            SELECT {CANDIDATE_COLUMNS}
            FROM posts p {ACTIVE_AUTHOR_JOIN}
            WHERE p.author_id = ANY(CAST(:author_ids AS bigint[])) AND p.author_id <> :user_id
              AND p.deleted_at IS NULL AND p.created_at >= :since {hub}
            ORDER BY p.created_at DESC, p.id DESC LIMIT :limit""", params)

    def find_by_topics(self, user_id, topic_ids, since, limit, hub_filter):
        if not topic_ids:
            return []
        params = {"user_id": user_id, "topic_ids": list(topic_ids), "since": since, "limit": limit}
        hub = self._hub_clause(hub_filter, params)
        return self._candidates(f"""
            SELECT {CANDIDATE_COLUMNS}
            FROM posts p {ACTIVE_AUTHOR_JOIN}
            WHERE p.deleted_at IS NULL AND p.author_id <> :user_id AND p.created_at >= :since {hub}
              AND EXISTS (SELECT 1 FROM post_topics pt
                          WHERE pt.post_id = p.id AND pt.topic_id = ANY(CAST(:topic_ids AS integer[])))
            ORDER BY p.created_at DESC, p.id DESC LIMIT :limit""", params)

    def find_by_ids(self, post_ids):
        if not post_ids:
            return []
        return self._candidates(f"""
            SELECT {CANDIDATE_COLUMNS} FROM posts p {ACTIVE_AUTHOR_JOIN}
            WHERE p.id = ANY(CAST(:ids AS bigint[])) AND p.deleted_at IS NULL""", {"ids": list(post_ids)})

    def find_newest_per_hub(self, user_id, per_hub):
        return self._candidates(f"""
            SELECT x.* FROM unnest(enum_range(NULL::hub_category)) AS h(hub)
            CROSS JOIN LATERAL (
                SELECT {CANDIDATE_COLUMNS}
                FROM posts p {ACTIVE_AUTHOR_JOIN}
                WHERE p.hub_category = h.hub AND p.deleted_at IS NULL AND p.author_id <> :user_id
                ORDER BY p.created_at DESC, p.id DESC LIMIT :per_hub
            ) AS x""", {"user_id": user_id, "per_hub": per_hub})

    def filter_active_ids(self, post_ids):
        if not post_ids:
            return []
        with self._engine.begin() as conn:
            rows = conn.execute(text(f"""
                SELECT p.id FROM posts p {ACTIVE_AUTHOR_JOIN}
                WHERE p.id = ANY(CAST(:ids AS bigint[])) AND p.deleted_at IS NULL"""), {"ids": list(post_ids)})
            return [r[0] for r in rows]

    def get_topic_ids(self, post_id):
        with self._engine.begin() as conn:
            rows = conn.execute(text("SELECT topic_id FROM post_topics WHERE post_id = :p"), {"p": post_id})
            return frozenset(r[0] for r in rows)

    def adjust_counter(self, post_id, interaction_type, delta):
        column = _COUNTER_COLUMN[interaction_type]
        with self._engine.begin() as conn:
            conn.execute(
                text(f"UPDATE posts SET {column} = GREATEST({column} + :d, 0) WHERE id = :p"),
                {"d": delta, "p": post_id})

    def add(self, post: NewPost) -> CreatedPost:
        with self._engine.begin() as conn:
            row = conn.execute(text("""
                INSERT INTO posts (author_id, hub_category, title, body, metadata)
                VALUES (:author, CAST(:hub AS hub_category), :title, :body, CAST(:meta AS jsonb))
                RETURNING id, created_at"""), {
                "author": post.author_id, "hub": post.hub_category.value, "title": post.title,
                "body": post.body,
                "meta": json.dumps(post.metadata) if post.metadata is not None else None,
            }).one()
            if post.topic_ids:
                conn.execute(
                    text("INSERT INTO post_topics (post_id, topic_id) VALUES (:p, :t)"),
                    [{"p": row.id, "t": t} for t in sorted(post.topic_ids)])
            return CreatedPost(row.id, row.created_at)
