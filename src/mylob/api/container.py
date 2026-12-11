"""Composition root: the only place that knows concrete classes of every layer."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from mylob.application.cache import InMemoryFeedCache
from mylob.application.event_bus import EventBus
from mylob.application.factory import build_event_bus, build_pipeline
from mylob.application.feed_service import FeedService
from mylob.application.scheduler import PeriodicJob
from mylob.application.security import PasswordHasher
from mylob.application.user_service import UserService
from mylob.infrastructure.db import create_db_engine, create_telemetry_engine
from mylob.infrastructure.postgres.account_repositories import (
    PostgresTopicRepository, PostgresUserRepository,
)
from mylob.infrastructure.postgres.follow_repository import PostgresFollowRepository
from mylob.infrastructure.postgres.interaction_repository import PostgresInteractionRepository
from mylob.infrastructure.postgres.post_repository import PostgresPostRepository
from mylob.infrastructure.postgres.seen_post_repository import PostgresSeenPostRepository
from mylob.infrastructure.postgres.trending_repository import PostgresTrendingRepository
from mylob.infrastructure.postgres.user_interest_repository import PostgresUserInterestRepository
from .security import JwtTokenService
from .settings import Settings


@dataclass
class Container:
    settings: Settings
    feed_service: FeedService
    user_service: UserService
    tokens: JwtTokenService
    event_bus: EventBus
    jobs: list[PeriodicJob]

    def start(self) -> None:
        self.event_bus.start()
        for job in self.jobs:
            job.start()

    def stop(self) -> None:
        for job in self.jobs:
            job.stop()
        self.event_bus.drain()
        self.event_bus.stop()


def build_container(settings: Settings) -> Container:
    engine = create_db_engine(settings.database_url)
    telemetry_engine = create_telemetry_engine(settings.database_url)
    cfg = settings.feed
    posts = PostgresPostRepository(engine)
    interests = PostgresUserInterestRepository(engine)
    follows = PostgresFollowRepository(engine)
    seen = PostgresSeenPostRepository(telemetry_engine)
    trending = PostgresTrendingRepository(engine)
    interactions = PostgresInteractionRepository(telemetry_engine)

    bus = build_event_bus(cfg, posts, interests, interactions, seen)
    pipeline = build_pipeline(cfg, posts, trending, seen)
    feed = FeedService(pipeline, InMemoryFeedCache(), interests, follows, posts, bus, cfg)
    users = UserService(PostgresUserRepository(engine), PostgresTopicRepository(engine),
                        interests, follows, posts, PasswordHasher(), cfg.affinity)
    jobs = [
        PeriodicJob("trending-refresh", cfg.trending_refresh_seconds,
                    lambda: trending.refresh(cfg.trending_window_hours, cfg.trending_top_n)),
        PeriodicJob("seen-purge", 3600,
                    lambda: seen.purge_older_than(
                        datetime.now(timezone.utc) - timedelta(days=cfg.seen_window_days)),
                    run_immediately=False),
    ]
    return Container(settings, feed, users, JwtTokenService(settings.jwt_secret, settings.jwt_ttl_minutes),
                     bus, jobs)
