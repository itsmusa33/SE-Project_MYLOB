from __future__ import annotations

from sqlalchemy import Engine, text

from mylob.domain.ports.repositories import FollowRepository


class PostgresFollowRepository(FollowRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def get_followee_ids(self, user_id):
        with self._engine.begin() as conn:
            rows = conn.execute(text("SELECT followee_id FROM follows WHERE follower_id = :u"), {"u": user_id})
            return frozenset(r[0] for r in rows)

    def follow(self, follower_id, followee_id):
        with self._engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO follows (follower_id, followee_id) VALUES (:a, :b)
                ON CONFLICT DO NOTHING"""), {"a": follower_id, "b": followee_id})

    def unfollow(self, follower_id, followee_id):
        with self._engine.begin() as conn:
            conn.execute(text("DELETE FROM follows WHERE follower_id = :a AND followee_id = :b"),
                         {"a": follower_id, "b": followee_id})
