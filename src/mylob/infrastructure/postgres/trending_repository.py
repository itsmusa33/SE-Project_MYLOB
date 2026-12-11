from __future__ import annotations

from sqlalchemy import Engine, text

from mylob.domain.ports.repositories import TrendingRepository
from ..db import read_only_engine
from ._rows import ACTIVE_AUTHOR_JOIN, CANDIDATE_COLUMNS, to_candidate


_TOP_SQL = {
    False: text(f"""
        SELECT {CANDIDATE_COLUMNS}
        FROM trending_posts t
        JOIN posts p ON p.id = t.post_id AND p.deleted_at IS NULL
        {ACTIVE_AUTHOR_JOIN}
        ORDER BY t.trend_score DESC, p.created_at DESC LIMIT :limit"""),
    True: text(f"""
        SELECT {CANDIDATE_COLUMNS}
        FROM trending_posts t
        JOIN posts p ON p.id = t.post_id AND p.deleted_at IS NULL AND p.hub_category = CAST(:hub AS hub_category)
        {ACTIVE_AUTHOR_JOIN}
        ORDER BY t.trend_score DESC, p.created_at DESC LIMIT :limit"""),
}


class PostgresTrendingRepository(TrendingRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._ro = read_only_engine(engine)

    def top(self, limit, hub_filter):
        params: dict = {"limit": limit}
        if hub_filter is not None:
            params["hub"] = hub_filter.value
        with self._ro.connect() as conn:
            rows = conn.execute(_TOP_SQL[hub_filter is not None], params)
            return [to_candidate(r) for r in rows]

    def refresh(self, window_hours, top_n):
        """Trend score = raw engagement halved every 24 h of age, over the last 72 h."""
        with self._engine.begin() as conn:
            conn.execute(text("DELETE FROM trending_posts"))
            conn.execute(text(f"""
                INSERT INTO trending_posts (post_id, trend_score, computed_at)
                SELECT p.id,
                       p.engagement_raw * power(0.5, extract(epoch FROM (now() - p.created_at)) / 86400.0),
                       now()
                FROM posts p {ACTIVE_AUTHOR_JOIN}
                WHERE p.deleted_at IS NULL AND p.created_at >= now() - make_interval(hours => :w)
                ORDER BY 2 DESC, p.created_at DESC LIMIT :n"""), {"w": window_hours, "n": top_n})
