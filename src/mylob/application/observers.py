"""Observer subsystem (FR-25..FR-30). Observers depend only on repository ports."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import timedelta

from mylob.domain.model.affinity import AffinityPolicy
from mylob.domain.model.enums import InteractionType
from mylob.domain.model.events import PostInteractedEvent
from mylob.domain.ports.repositories import (
    InteractionRepository, PostRepository, SeenPostRepository, UserInterestRepository,
)

logger = logging.getLogger(__name__)

TOGGLE_TYPES = frozenset({InteractionType.LIKE, InteractionType.BOOKMARK})
COUNTED_TYPES = frozenset({InteractionType.LIKE, InteractionType.COMMENT, InteractionType.BOOKMARK})


class FeedObserver(ABC):
    #: If a critical observer fails every retry, the bus stops dispatching that event.
    critical: bool = False

    @abstractmethod
    def interested_in(self, event: PostInteractedEvent) -> bool: ...

    @abstractmethod
    def handle(self, event: PostInteractedEvent) -> None: ...


class InteractionLogger(FeedObserver):
    """Persists the event. MUST be subscribed first: it flags duplicates so that
    later observers never double count a repeated LIKE/BOOKMARK."""

    critical = True

    def __init__(self, interaction_repo: InteractionRepository) -> None:
        self._repo = interaction_repo

    def interested_in(self, event: PostInteractedEvent) -> bool:
        return True

    def handle(self, event: PostInteractedEvent) -> None:
        if event.is_removal:
            changed = self._repo.remove(event.user_id, event.post_id, event.interaction_type)
        else:
            changed = self._repo.add_if_absent(
                event.user_id, event.post_id, event.interaction_type, event.occurred_at)
        if not changed:
            event.mark_duplicate()


class AffinityUpdater(FeedObserver):
    """Hybrid interest model, implicit half (FR-28, FR-29, E13, E14)."""

    def __init__(
        self, post_repo: PostRepository, interest_repo: UserInterestRepository,
        interaction_repo: InteractionRepository, policy: AffinityPolicy | None = None,
    ) -> None:
        self._posts = post_repo
        self._interests = interest_repo
        self._interactions = interaction_repo
        self._policy = policy or AffinityPolicy()

    def interested_in(self, event: PostInteractedEvent) -> bool:
        return (
            self._policy.delta_for(event.interaction_type) > 0
            and not event.is_removal
            and not event.is_duplicate
        )

    def handle(self, event: PostInteractedEvent) -> None:
        if self._is_rate_capped(event):
            return
        topic_ids = self._posts.get_topic_ids(event.post_id)
        if not topic_ids:
            return
        delta = self._policy.delta_for(event.interaction_type)
        existing = {i.topic_id: i for i in self._interests.get_interests(event.user_id)}
        for topic_id in topic_ids:
            current = existing.get(topic_id)
            base = self._policy.current(current, event.occurred_at) if current else 0.0
            self._interests.save_affinity(
                event.user_id, topic_id, self._policy.clamp(base + delta), event.occurred_at)

    def _is_rate_capped(self, event: PostInteractedEvent) -> bool:
        if event.interaction_type is not InteractionType.CLICK:
            return False
        since = event.occurred_at - timedelta(seconds=self._policy.click_cooldown_seconds)
        # `before=occurred_at` excludes this event's own row, so observer order is irrelevant.
        return self._interactions.count_since(
            event.user_id, event.post_id, InteractionType.CLICK, since, event.occurred_at) > 0


class SeenTracker(FeedObserver):
    def __init__(self, seen_repo: SeenPostRepository) -> None:
        self._seen = seen_repo

    def interested_in(self, event: PostInteractedEvent) -> bool:
        return event.interaction_type is InteractionType.IMPRESSION

    def handle(self, event: PostInteractedEvent) -> None:
        self._seen.mark_seen(event.user_id, event.post_id, event.occurred_at)


class EngagementCounter(FeedObserver):
    """Counters live here, not in DB triggers (FR-30)."""

    def __init__(self, post_repo: PostRepository) -> None:
        self._posts = post_repo

    def interested_in(self, event: PostInteractedEvent) -> bool:
        return event.interaction_type in COUNTED_TYPES and not event.is_duplicate

    def handle(self, event: PostInteractedEvent) -> None:
        self._posts.adjust_counter(event.post_id, event.interaction_type, self._delta_for(event))

    @staticmethod
    def _delta_for(event: PostInteractedEvent) -> int:
        return -1 if event.is_removal else 1
