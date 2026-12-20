from __future__ import annotations

import os
from dataclasses import dataclass

from mylob.application.config import FeedConfig
from mylob.domain.model.values import ScoringWeights


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    jwt_ttl_minutes: int
    environment: str
    allow_feed_debug: bool
    cors_origins: tuple[str, ...]
    feed: FeedConfig

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        e = os.environ if env is None else env
        environment = e.get("MYLOB_ENV", "development")
        secret = e.get("MYLOB_JWT_SECRET", "")
        if not secret:
            if environment == "production":
                raise RuntimeError("MYLOB_JWT_SECRET must be set in production")
            secret = "dev-only-secret-change-me-0123456789abcdef"   # >= 32 bytes for HS256

        weights = ScoringWeights(                      # fails fast on invalid weights (FR-15)
            w_interest=float(e.get("MYLOB_W_INTEREST", 0.40)),
            w_recency=float(e.get("MYLOB_W_RECENCY", 0.25)),
            w_engagement=float(e.get("MYLOB_W_ENGAGEMENT", 0.20)),
            w_follow=float(e.get("MYLOB_W_FOLLOW", 0.15)),
        )
        feed = FeedConfig(
            strategy_name=e.get("MYLOB_RANKING_STRATEGY", "weighted_linear"),
            weights=weights,
            half_life_hours=float(e.get("MYLOB_HALF_LIFE_HOURS", 48)),
            cache_ttl_seconds=int(e.get("MYLOB_CACHE_TTL_SECONDS", 60)),
        )
        origins = tuple(o.strip() for o in e.get("MYLOB_CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip())
        raw_db_url = e.get("MYLOB_DATABASE_URL") or e.get("DATABASE_URL") or "postgresql+psycopg://mylob:mylob@localhost:5432/mylob"
        return cls(
            database_url=_normalize_database_url(raw_db_url),
            jwt_secret=secret,
            jwt_ttl_minutes=int(e.get("MYLOB_JWT_TTL_MINUTES", 60)),
            environment=environment,
            allow_feed_debug=e.get("MYLOB_ALLOW_FEED_DEBUG", "true" if environment != "production" else "false").lower() == "true",
            cors_origins=origins,
            feed=feed,
        )
