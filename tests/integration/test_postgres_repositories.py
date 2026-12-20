from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from mylob.domain.model.entities import NewPost
from mylob.domain.model.enums import HubCategory, InteractionType
from mylob.domain.ports.repositories import DuplicateAccountError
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


def _create_user(users: PostgresUserRepository, idx: int) -> int:
    return users.add(f"u{idx}@example.com", f"user_{idx}", f"User {idx}", "hash").id


def _soft_delete_user(engine: Engine, user_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE users SET deleted_at = now() WHERE id = :id"), {"id": user_id})


def _soft_delete_post(engine: Engine, post_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE posts SET deleted_at = now() WHERE id = :id"), {"id": post_id})


def _set_post_created_at(engine: Engine, post_id: int, created_at: datetime) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE posts SET created_at = :ts WHERE id = :id"),
            {"id": post_id, "ts": created_at},
        )


class TestPostgresUserAndTopicRepositories:
    def test_user_add_lookup_duplicate_and_soft_delete_FR13(
        self, clean_db: Engine, user_repo: PostgresUserRepository
    ) -> None:
        u = user_repo.add("Musa@Example.com", "musa_1", "Musa", "scrypt$hash")
        assert u.id > 0
        assert u.onboarding_completed is False

        assert user_repo.get_by_email("musa@example.com").id == u.id
        assert user_repo.get_by_id(u.id).username == "musa_1"

        with pytest.raises(DuplicateAccountError):
            user_repo.add("MUSA@example.com", "other_user", "Other", "hash")