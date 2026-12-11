from __future__ import annotations

from sqlalchemy import Engine, text

from mylob.domain.ports.repositories import SeenPostRepository
from ..db import read_only_engine


_FILTER_SEEN_SQL = text("""
    SELECT post_id FROM seen_posts
    WHERE user_id = :u AND post_id = ANY(CAST(:ids AS bigint[])) AND seen_at >= :since""")
_MARK_SEEN_SQL = text("""
    INSERT INTO seen_posts (user_id, post_id, seen_at) VALUES (:u, :p, :ts)
    ON CONFLICT (user_id, post_id) DO UPDATE SET seen_at = EXCLUDED.seen_at""")
_PURGE_SEEN_SQL = text("DELETE FROM seen_posts WHERE seen_at < :c")


class PostgresSeenPostRepository(SeenPostRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._ro = read_only_engine(engine)

    def filter_seen(self, user_id, post_ids, since):
        if not post_ids:
            return frozenset()
        with self._ro.connect() as conn:
            rows = conn.execute(_FILTER_SEEN_SQL, {"u": user_id, "ids": list(post_ids), "since": since})
            return frozenset(r[0] for r in rows)

    def mark_seen(self, user_id, post_id, seen_at):
        with self._ro.connect() as conn:
            conn.execute(_MARK_SEEN_SQL, {"u": user_id, "p": post_id, "ts": seen_at})

    def purge_older_than(self, cutoff):
        with self._ro.connect() as conn:
            return conn.execute(_PURGE_SEEN_SQL, {"c": cutoff}).rowcount
