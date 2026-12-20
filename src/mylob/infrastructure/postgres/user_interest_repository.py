
from __future__ import annotations

from sqlalchemy import Engine, text

from mylob.domain.model.affinity import UserInterest
from mylob.domain.ports.repositories import UserInterestRepository
from ..db import read_only_engine


_GET_INTERESTS_SQL = text("""
    SELECT user_id, topic_id, affinity, is_explicit, updated_at
    FROM user_interests WHERE user_id = :u
""")

_DESELECT_REMOVED_SQL = text("""
    UPDATE user_interests
    SET is_explicit = false
    WHERE user_id = :u
      AND is_explicit
      AND NOT (topic_id = ANY(CAST(:ids AS integer[])))
""")

_UPSERT_EXPLICIT_SQL = text("""
    INSERT INTO user_interests (user_id, topic_id, affinity, is_explicit)
    SELECT :u, t, :seed, true
    FROM unnest(CAST(:ids AS integer[])) AS t
    ON CONFLICT (user_id, topic_id) DO UPDATE
    SET is_explicit = true,
        affinity = GREATEST(user_interests.affinity, EXCLUDED.affinity),
        updated_at = now()
""")

_SAVE_AFFINITY_SQL = text("""
    INSERT INTO user_interests
        (user_id, topic_id, affinity, is_explicit, created_at, updated_at)
    VALUES (:u, :t, :a, false, :ts, :ts)
    ON CONFLICT (user_id, topic_id) DO UPDATE
    SET affinity = EXCLUDED.affinity,
        updated_at = EXCLUDED.updated_at
""")


class PostgresUserInterestRepository(UserInterestRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._ro = read_only_engine(engine)

    def get_interests(self, user_id):
        with self._ro.connect() as conn:
            rows = conn.execute(_GET_INTERESTS_SQL, {"u": user_id})
            return [
                UserInterest(
                    r.user_id,
                    r.topic_id,
                    float(r.affinity),
                    r.is_explicit,
                    r.updated_at
                )
                for r in rows
            ]

    def replace_explicit(self, user_id, topic_ids, seed_affinity):
        ids = sorted(topic_ids)

        with self._engine.begin() as conn:
            conn.execute(
                _DESELECT_REMOVED_SQL,
                {"u": user_id, "ids": ids}
            )

            if ids:
                conn.execute(
                    _UPSERT_EXPLICIT_SQL,
                    {"u": user_id, "ids": ids, "seed": seed_affinity}
                )

    def save_affinity(self, user_id, topic_id, affinity, touched_at):
        with self._engine.begin() as conn:
            conn.execute(
                _SAVE_AFFINITY_SQL,
                {
                    "u": user_id,
                    "t": topic_id,
                    "a": affinity,
                    "ts": touched_at
                }
            )
