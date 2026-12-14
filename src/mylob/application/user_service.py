"""Account, onboarding, social-graph and post-authoring use cases."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Callable, Mapping, Optional

from mylob.domain.model.affinity import AffinityPolicy, UserInterest
from mylob.domain.model.entities import CreatedPost, NewPost, Topic, UserAccount
from mylob.domain.model.enums import HubCategory
from mylob.domain.ports.repositories import (
    DuplicateAccountError, FollowRepository, PostRepository, TopicRepository,
    UserInterestRepository, UserRepository,
)
from .errors import Conflict, Unauthorized, ValidationFailed
from .security import PasswordHasher

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,50}$")
MIN_INTERESTS, MAX_INTERESTS, MAX_POST_TAGS = 3, 10, 5


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserService:
    def __init__(
        self, users: UserRepository, topics: TopicRepository, interests: UserInterestRepository,
        follows: FollowRepository, posts: PostRepository, hasher: PasswordHasher | None = None,
        policy: AffinityPolicy | None = None, clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._users, self._topics, self._interests = users, topics, interests
        self._follows, self._posts = follows, posts
        self._hasher = hasher or PasswordHasher()
        self._policy = policy or AffinityPolicy()
        self._clock = clock
        self._dummy_hash = self._hasher.hash("not-a-real-password")

    # ---- accounts ----------------------------------------------------------------
    def register(self, email: str, username: str, display_name: str, password: str) -> UserAccount:
        email = email.strip()
        if not _EMAIL_RE.match(email):
            raise ValidationFailed("Invalid email address")
        if not _USERNAME_RE.match(username):
            raise ValidationFailed("Username must be 3-50 letters, digits, '_' or '.'")
        if not display_name.strip():
            raise ValidationFailed("Display name is required")
        if len(password) < 8:
            raise ValidationFailed("Password must be at least 8 characters")
        try:
            return self._users.add(email, username, display_name.strip(), self._hasher.hash(password))
        except DuplicateAccountError as exc:
            raise Conflict("Email or username already in use") from exc

    def authenticate(self, email: str, password: str) -> UserAccount:
        user = self._users.get_by_email(email.strip())
        # Always run one scrypt verification so response time does not reveal
        # whether the email exists.
        ok = self._hasher.verify(password, user.password_hash if user else self._dummy_hash)
        if user is None or not ok:
            raise Unauthorized("Invalid credentials")
        return user

    # ---- interests (FR-01..FR-03) ----------------------------------------------------
    def list_topics(self) -> list[Topic]:
        return self._topics.list_active()

    def set_interests(self, user_id: int, topic_ids: list[int]) -> None:
        unique = frozenset(topic_ids)
        if len(unique) != len(topic_ids):
            raise ValidationFailed("Duplicate topic ids")
        user = self._users.get_by_id(user_id)
        min_required = 0 if (user is not None and user.onboarding_completed) else MIN_INTERESTS
        if not min_required <= len(unique) <= MAX_INTERESTS:
            raise ValidationFailed(f"Select {min_required} to {MAX_INTERESTS} interests")
        if unique and self._topics.active_ids_among(unique) != unique:
            raise ValidationFailed("Unknown or inactive topic id")
        self._interests.replace_explicit(user_id, unique, self._policy.seed_affinity)
        self._users.mark_onboarded(user_id, self._clock())

    def get_explicit_interests(self, user_id: int) -> list[UserInterest]:
        now = self._clock()
        return sorted(
            (
                UserInterest(
                    i.user_id, i.topic_id, self._policy.current(i, now), i.is_explicit, i.updated_at
                )
                for i in self._interests.get_interests(user_id)
                if i.is_explicit
            ),
            key=lambda i: i.topic_id,
        )

    # ---- social graph (FR-05) -----------------------------------------------------------
    def follow(self, follower_id: int, followee_id: int) -> None:
        self._check_followable(follower_id, followee_id)
        self._follows.follow(follower_id, followee_id)

    def unfollow(self, follower_id: int, followee_id: int) -> None:
        if follower_id == followee_id:
            raise ValidationFailed("You cannot follow yourself")
        self._follows.unfollow(follower_id, followee_id)

    def _check_followable(self, follower_id: int, followee_id: int) -> None:
        if follower_id == followee_id:
            raise ValidationFailed("You cannot follow yourself")
        if self._users.get_by_id(followee_id) is None:
            raise ValidationFailed("Unknown or inactive user")

    # ---- posts (FR-07, FR-08) --------------------------------------------------------------
    def create_post(
        self, author_id: int, hub_category: HubCategory, title: str, body: str,
        topic_ids: list[int], metadata: Optional[Mapping[str, object]] = None,
    ) -> CreatedPost:
        if not title.strip() or len(title) > 200:
            raise ValidationFailed("Title is required (max 200 characters)")
        if not body.strip():
            raise ValidationFailed("Body is required")
        unique = frozenset(topic_ids)
        if len(unique) > MAX_POST_TAGS:
            raise ValidationFailed(f"A post may have at most {MAX_POST_TAGS} topic tags")
        if unique and self._topics.active_ids_among(unique) != unique:
            raise ValidationFailed("Unknown or inactive topic id")
        if metadata is not None and not isinstance(metadata, Mapping):
            raise ValidationFailed("metadata must be a JSON object")
        return self._posts.add(NewPost(author_id, hub_category, title.strip(), body, unique, metadata))
