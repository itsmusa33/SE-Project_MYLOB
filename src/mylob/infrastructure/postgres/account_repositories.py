from __future__ import annotations

from typing import Optional

from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from mylob.domain.model.entities import Topic, UserAccount
from mylob.domain.ports.repositories import DuplicateAccountError, TopicRepository, UserRepository
from ..db import read_only_engine

_USER_COLS = "id, email, username, display_name, password_hash, onboarding_completed_at IS NOT NULL AS onboarded"


def _account(r) -> UserAccount:
    return UserAccount(r.id, r.email, r.username, r.display_name, r.password_hash, r.onboarded)


class PostgresUserRepository(UserRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._ro = read_only_engine(engine)

    def add(self, email, username, display_name, password_hash):
        try:
            with self._engine.begin() as conn:
                row = conn.execute(text(f"""
                    INSERT INTO users (email, username, display_name, password_hash)
                    VALUES (:e, :u, :d, :h) RETURNING {_USER_COLS}"""),
                    {"e": email, "u": username, "d": display_name, "h": password_hash}).one()
                return _account(row)
        except IntegrityError as exc:           # unique(lower(email)) / unique(lower(username))
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise DuplicateAccountError() from exc
            raise

    def get_by_email(self, email) -> Optional[UserAccount]:
        with self._ro.connect() as conn:
            row = conn.execute(text(
                f"SELECT {_USER_COLS} FROM users WHERE lower(email) = lower(:e) AND deleted_at IS NULL"),
                {"e": email}).first()
            return _account(row) if row else None

    def get_by_id(self, user_id) -> Optional[UserAccount]:
        with self._ro.connect() as conn:
            row = conn.execute(text(
                f"SELECT {_USER_COLS} FROM users WHERE id = :i AND deleted_at IS NULL"), {"i": user_id}).first()
            return _account(row) if row else None

    def mark_onboarded(self, user_id, at):
        with self._engine.begin() as conn:
            conn.execute(text("""
                UPDATE users SET onboarding_completed_at = COALESCE(onboarding_completed_at, :at)
                WHERE id = :i"""), {"i": user_id, "at": at})


class PostgresTopicRepository(TopicRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._ro = read_only_engine(engine)

    def list_active(self):
        with self._ro.connect() as conn:
            rows = conn.execute(text("SELECT id, slug, name FROM topics WHERE is_active ORDER BY name"))
            return [Topic(r.id, r.slug, r.name) for r in rows]

    def active_ids_among(self, topic_ids):
        if not topic_ids:
            return frozenset()
        with self._ro.connect() as conn:
            rows = conn.execute(text("SELECT id FROM topics WHERE is_active AND id = ANY(CAST(:ids AS integer[]))"),
                                {"ids": sorted(topic_ids)})
            return frozenset(r[0] for r in rows)
