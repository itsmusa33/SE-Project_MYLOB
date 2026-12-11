"""Repository ports (dependency inversion). Implemented in mylob.infrastructure.

Contracts every implementation must honour:
  * posts with deleted_at set, and posts by authors with deleted_at set, are never
    returned (FR-13, E17);
  * the requesting user's own posts are never returned by candidate queries (FR-13);
  * candidate queries return at most `limit` rows, newest first.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from ..model.entities import CreatedPost, NewPost, Topic, UserAccount
from ..model.enums import HubCategory, InteractionType
from ..model.affinity import UserInterest
from ..model.values import PostCandidate


class PostRepository(ABC):
    @abstractmethod
    def find_by_followed_authors(
        self, user_id: int, author_ids: frozenset[int], since: datetime, limit: int,
        hub_filter: Optional[HubCategory],
    ) -> list[PostCandidate]: ...

    @abstractmethod
    def find_by_topics(
        self, user_id: int, topic_ids: frozenset[int], since: datetime, limit: int,
        hub_filter: Optional[HubCategory],
    ) -> list[PostCandidate]: ...

    @abstractmethod
    def find_by_ids(self, post_ids: list[int]) -> list[PostCandidate]: ...

    @abstractmethod
    def find_newest_per_hub(self, user_id: int, per_hub: int) -> list[PostCandidate]: ...

    @abstractmethod
    def filter_active_ids(self, post_ids: list[int]) -> list[int]:
        """Subset of ids whose post and author are not soft-deleted (E17)."""

    @abstractmethod
    def get_topic_ids(self, post_id: int) -> frozenset[int]: ...

    @abstractmethod
    def adjust_counter(self, post_id: int, interaction_type: InteractionType, delta: int) -> None:
        """Atomically add delta to like/comment/bookmark count, floored at 0 (FR-30)."""

    @abstractmethod
    def add(self, post: NewPost) -> CreatedPost: ...


class UserInterestRepository(ABC):
    @abstractmethod
    def get_interests(self, user_id: int) -> list[UserInterest]: ...

    @abstractmethod
    def replace_explicit(self, user_id: int, topic_ids: frozenset[int], seed_affinity: float) -> None:
        """Make exactly `topic_ids` the explicit set (FR-01/02).

        New explicit tags start at max(existing, seed); removed explicit tags are reset
        to affinity 0.0 and become non-explicit (E15).
        """

    @abstractmethod
    def save_affinity(self, user_id: int, topic_id: int, affinity: float, touched_at: datetime) -> None:
        """Upsert a learned affinity; must not change is_explicit of an existing row."""


class FollowRepository(ABC):
    @abstractmethod
    def get_followee_ids(self, user_id: int) -> frozenset[int]: ...

    @abstractmethod
    def follow(self, follower_id: int, followee_id: int) -> None:
        """Idempotent (FR-05)."""

    @abstractmethod
    def unfollow(self, follower_id: int, followee_id: int) -> None:
        """Idempotent (FR-05)."""


class SeenPostRepository(ABC):
    @abstractmethod
    def filter_seen(self, user_id: int, post_ids: list[int], since: datetime) -> frozenset[int]: ...

    @abstractmethod
    def mark_seen(self, user_id: int, post_id: int, seen_at: datetime) -> None: ...

    @abstractmethod
    def purge_older_than(self, cutoff: datetime) -> int: ...


class TrendingRepository(ABC):
    @abstractmethod
    def top(self, limit: int, hub_filter: Optional[HubCategory]) -> list[PostCandidate]: ...

    @abstractmethod
    def refresh(self, window_hours: int, top_n: int) -> None:
        """Recompute the cached trending list (FR-31)."""


class InteractionRepository(ABC):
    @abstractmethod
    def add_if_absent(
        self, user_id: int, post_id: int, interaction_type: InteractionType, occurred_at: datetime
    ) -> bool:
        """Insert the event. Returns False only when a LIKE/BOOKMARK already exists."""

    @abstractmethod
    def remove(self, user_id: int, post_id: int, interaction_type: InteractionType) -> bool:
        """Delete a LIKE/BOOKMARK row. Returns False when nothing was there."""

    @abstractmethod
    def count_since(
        self, user_id: int, post_id: int, interaction_type: InteractionType,
        since: datetime, before: datetime,
    ) -> int:
        """Events with since <= created_at < before (backs the E14 rate-cap)."""


class DuplicateAccountError(Exception):
    """Raised by UserRepository.add on a unique email/username violation."""


class UserRepository(ABC):
    @abstractmethod
    def add(self, email: str, username: str, display_name: str, password_hash: str) -> UserAccount: ...

    @abstractmethod
    def get_by_email(self, email: str) -> Optional[UserAccount]: ...

    @abstractmethod
    def get_by_id(self, user_id: int) -> Optional[UserAccount]:
        """Returns None for soft-deleted users."""

    @abstractmethod
    def mark_onboarded(self, user_id: int, at: datetime) -> None: ...


class TopicRepository(ABC):
    @abstractmethod
    def list_active(self) -> list[Topic]: ...

    @abstractmethod
    def active_ids_among(self, topic_ids: frozenset[int]) -> frozenset[int]: ...
