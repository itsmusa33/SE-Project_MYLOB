from __future__ import annotations

import os
from typing import Iterator

import pytest
from sqlalchemy import Engine, text

from mylob.infrastructure.db import create_db_engine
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

DEFAULT_TOPICS = (
    ("machine-learning", "Machine Learning"),
    ("web-development", "Web Development"),
    ("databases", "Databases"),
    ("networking", "Networking"),
    ("cybersecurity", "Cybersecurity"),
    ("mobile-apps", "Mobile Apps"),
    ("open-source", "Open Source"),
    ("career", "Career and Internships"),
)


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    url = os.environ.get("MYLOB_TEST_DATABASE_URL")
    if not url:
        pytest.skip("MYLOB_TEST_DATABASE_URL is not set")
    engine = create_db_engine(url, pool_size=5, max_overflow=5)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def clean_db(db_engine: Engine) -> Engine:
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE users, topics, posts, post_topics, user_interests, "
                "follows, interactions, seen_posts, trending_posts RESTART IDENTITY CASCADE"
            )
        )
        conn.execute(
            text("INSERT INTO topics (slug, name) VALUES (:slug, :name)"),
            [{"slug": slug, "name": name} for slug, name in DEFAULT_TOPICS],
        )
    return db_engine


@pytest.fixture
def user_repo(clean_db: Engine) -> PostgresUserRepository:
    return PostgresUserRepository(clean_db)


@pytest.fixture
def topic_repo(clean_db: Engine) -> PostgresTopicRepository:
    return PostgresTopicRepository(clean_db)


@pytest.fixture
def follow_repo(clean_db: Engine) -> PostgresFollowRepository:
    return PostgresFollowRepository(clean_db)


@pytest.fixture
def post_repo(clean_db: Engine) -> PostgresPostRepository:
    return PostgresPostRepository(clean_db)


@pytest.fixture
def interest_repo(clean_db: Engine) -> PostgresUserInterestRepository:
    return PostgresUserInterestRepository(clean_db)


@pytest.fixture
def interaction_repo(clean_db: Engine) -> PostgresInteractionRepository:
    return PostgresInteractionRepository(clean_db)


@pytest.fixture
def seen_repo(clean_db: Engine) -> PostgresSeenPostRepository:
    return PostgresSeenPostRepository(clean_db)


@pytest.fixture
def trending_repo(clean_db: Engine) -> PostgresTrendingRepository:
    return PostgresTrendingRepository(clean_db)
