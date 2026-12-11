from __future__ import annotations

from sqlalchemy import Engine, text

from mylob.domain.model.enums import InteractionType
from mylob.domain.ports.repositories import InteractionRepository
from ..db import read_only_engine

_TOGGLE = {InteractionType.LIKE, InteractionType.BOOKMARK}


_INSERT_TOGGLE_SQL = text("""
    INSERT INTO interactions (user_id, post_id, type, created_at)
    VALUES (:u, :p, CAST(:t AS interaction_type), :ts)
    ON CONFLICT (user_id, post_id, type) WHERE type IN ('LIKE', 'BOOKMARK')
    DO NOTHING RETURNING id""")
_INSERT_EVENT_SQL = text("""
    INSERT INTO interactions (user_id, post_id, type, created_at)
    VALUES (:u, :p, CAST(:t AS interaction_type), :ts)""")
_DELETE_EVENT_SQL = text("""
    DELETE FROM interactions
    WHERE user_id = :u AND post_id = :p AND type = CAST(:t AS interaction_type)
    RETURNING id""")
_COUNT_SINCE_SQL = text("""
    SELECT count(*) FROM interactions
    WHERE user_id = :u AND post_id = :p AND type = CAST(:t AS interaction_type)
      AND created_at >= :since AND created_at < :before""")


class PostgresInteractionRepository(InteractionRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._ro = read_only_engine(engine)

    def add_if_absent(self, user_id, post_id, interaction_type, occurred_at):
        params = {"u": user_id, "p": post_id, "t": interaction_type.value, "ts": occurred_at}
        with self._ro.connect() as conn:
            if interaction_type in _TOGGLE:
                # Conflict target must match the partial unique index exactly.
                row = conn.execute(_INSERT_TOGGLE_SQL, params).first()
                return row is not None
            conn.execute(_INSERT_EVENT_SQL, params)
            return True

    def remove(self, user_id, post_id, interaction_type):
        with self._ro.connect() as conn:
            row = conn.execute(
                _DELETE_EVENT_SQL,
                {"u": user_id, "p": post_id, "t": interaction_type.value},
            ).first()
            return row is not None

    def count_since(self, user_id, post_id, interaction_type, since, before):
        """Index range scan on ix_interactions_user_post_created (E14)."""
        with self._ro.connect() as conn:
            return conn.execute(
                _COUNT_SINCE_SQL,
                {"u": user_id, "p": post_id, "t": interaction_type.value,
                 "since": since, "before": before}).scalar_one()
