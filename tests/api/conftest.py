from __future__ import annotations

import os
from typing import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from mylob.api.app import create_app
from mylob.api.settings import Settings
from mylob.infrastructure.db import create_db_engine

DEFAULT_TOPICS = (
    ("machine-learning", "Machine Learning"),
    ("web-development", "Web Development"),
    ("databases", "Databases"),
    ("networking", "Networking"),
    ("cybersecurity", "Cybersecurity"),
    ("mobile-apps", "Mobile Apps"),
    ("open-source", "Open Source"),
    ("career", "Career and Internships"),
    ("artificial-intelligence", "Artificial Intelligence"),
    ("cloud-computing", "Cloud Computing"),
)


@pytest.fixture(scope="session")
def api_db_url() -> str:
    url = os.environ.get("MYLOB_TEST_DATABASE_URL")
    if not url:
        pytest.skip("MYLOB_TEST_DATABASE_URL is not set")
    return url


@pytest.fixture(scope="session")
def api_engine(api_db_url: str) -> Iterator[Engine]:
    engine = create_db_engine(api_db_url, pool_size=5, max_overflow=5)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def clean_api_db(api_engine: Engine) -> Engine:
    with api_engine.begin() as conn:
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
    return api_engine


@pytest.fixture
def make_client(api_db_url: str) -> Iterator[Callable[..., TestClient]]:
    clients: list[tuple[TestClient, object]] = []

    def _factory(
        *,
        allow_feed_debug: bool = True,
        cache_ttl_seconds: int = 60,
    ) -> TestClient:
        settings = Settings.from_env(
            {
                "MYLOB_DATABASE_URL": api_db_url,
                "MYLOB_JWT_SECRET": "test-secret-key-at-least-32-characters-long",
                "MYLOB_ALLOW_FEED_DEBUG": "true" if allow_feed_debug else "false",
                "MYLOB_CACHE_TTL_SECONDS": str(cache_ttl_seconds),
            }
        )
        app = create_app(settings=settings)
        client = TestClient(app)
        client.__enter__()
        clients.append((client, app.state.container))
        return client

    try:
        yield _factory
    finally:
        for client, container in reversed(clients):
            client.__exit__(None, None, None)
            container.feed_service._posts._engine.dispose()
            container.feed_service._pipeline._filters[1]._seen._engine.dispose()


@pytest.fixture
def client(make_client: Callable[..., TestClient]) -> TestClient:
    return make_client(allow_feed_debug=True, cache_ttl_seconds=60)
