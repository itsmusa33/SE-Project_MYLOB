"""FeedService: thin orchestration (no ranking logic lives here)."""
from __future__ import annotations

import base64
import json
import logging
from dataclasses import replace
from datetime import datetime, timezone
from typing import Callable, Optional

from mylob.domain.model.affinity import AffinityProfile
from mylob.domain.model.enums import HubCategory, InteractionType
from mylob.domain.model.events import PostInteractedEvent
from mylob.domain.model.values import FeedRequest, FeedResult, UserProfile
from mylob.domain.ports.repositories import (
    FollowRepository, PostRepository, UserInterestRepository,
)
from mylob.domain.ranking.pipeline import FeedPipeline
from .cache import FeedCache
from .config import FeedConfig
from .errors import ValidationFailed
from .event_bus import EventBus
from .observers import TOGGLE_TYPES

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FeedService:
    def __init__(
        self, pipeline: FeedPipeline, feed_cache: FeedCache,
        interest_repo: UserInterestRepository, follow_repo: FollowRepository,
        post_repo: PostRepository, event_bus: EventBus, config: FeedConfig | None = None,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._pipeline = pipeline
        self._cache = feed_cache
        self._interests = interest_repo
        self._follows = follow_repo
        self._posts = post_repo
        self._bus = event_bus
        self._config = config or FeedConfig()
        self._clock = clock

    # ---- read path -------------------------------------------------------------
    def get_feed(
        self, user_id: int, limit: Optional[int] = None, cursor: Optional[str] = None,
        hub_filter: Optional[HubCategory] = None,
    ) -> FeedResult:
        limit = self._config.default_limit if limit is None else limit
        if not 1 <= limit <= self._config.max_limit:
            raise ValidationFailed(f"limit must be between 1 and {self._config.max_limit}")
        now = self._clock()
        hub_key = hub_filter.value if hub_filter else "all"

        offset, expired, full = 0, False, None
        if cursor:
            snapshot_id, offset = self._decode_cursor(cursor)
            cached = self._cache.get(user_id, hub_key)
            if cached is not None and cached.snapshot_id == snapshot_id:
                full = cached
            else:               # E16: cache expired or superseded -> restart at page 1
                offset, expired = 0, True
        from_cache = full is not None
        if not from_cache:
            request = FeedRequest(user_id, limit, hub_filter, now, self._build_profile(user_id, now))
            full = self._pipeline.execute(request)
            self._cache.put(user_id, hub_key, full, self._config.cache_ttl_seconds)

        page = full.page(offset, limit)
        if from_cache:
            page = self._drop_inactive(page)  # E17: filter deleted posts at read time on cache hit
        page = replace(
            page, cursor_expired=expired,
            next_cursor=(self._encode_cursor(full.snapshot_id, page.next_offset)
                         if page.next_offset is not None else None),
        )
        self._publish_impressions(user_id, page, now)
        self._log(user_id, page, full)
        return page

    # ---- write path (stage 4 telemetry) ------------------------------------------
    def record_interaction(
        self, user_id: int, post_id: int, interaction_type: InteractionType, is_removal: bool = False,
    ) -> None:
        if is_removal and interaction_type not in TOGGLE_TYPES:
            raise ValidationFailed("Only LIKE and BOOKMARK can be removed")
        if not self._posts.filter_active_ids([post_id]):
            raise ValidationFailed("Unknown or inactive post")
        self._bus.publish(PostInteractedEvent(
            user_id=user_id, post_id=post_id, interaction_type=interaction_type,
            occurred_at=self._clock(), is_removal=is_removal))

    # ---- helpers ------------------------------------------------------------------
    def _build_profile(self, user_id: int, now: datetime) -> UserProfile:
        interests = self._interests.get_interests(user_id)
        followees = self._follows.get_followee_ids(user_id)
        return UserProfile(
            user_id=user_id,
            affinities=AffinityProfile.from_interests(interests, self._config.affinity, now),
            followee_ids=followees,
            has_history=any(not i.is_explicit for i in interests),
        )

    def _drop_inactive(self, page: FeedResult) -> FeedResult:
        if not page.items:
            return page
        active = set(self._posts.filter_active_ids([p.candidate.post_id for p in page.items]))
        if len(active) == len(page.items):
            return page
        return replace(page, items=tuple(p for p in page.items if p.candidate.post_id in active))

    def _publish_impressions(self, user_id: int, page: FeedResult, now: datetime) -> None:
        try:
            for p in page.items:
                self._bus.publish(PostInteractedEvent(
                    user_id, p.candidate.post_id, InteractionType.IMPRESSION, now))
        except Exception:  # noqa: BLE001 - FR-26: telemetry must never fail the feed
            logger.exception("failed to publish impressions")

    def _log(self, user_id: int, page: FeedResult, full: FeedResult) -> None:
        t = full.timings
        logger.info(
            "feed_served user=%s mode=%s candidates=%d ranked=%d returned=%d "
            "candidate_ms=%.1f scoring_ms=%.1f rerank_ms=%.1f",
            user_id, page.mode.value, full.candidate_count, full.total_ranked, len(page.items),
            t.candidate_ms, t.scoring_ms, t.rerank_ms)

    @staticmethod
    def _encode_cursor(snapshot_id: str, offset: int) -> str:
        raw = json.dumps({"s": snapshot_id, "o": offset}, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    @staticmethod
    def _decode_cursor(cursor: str) -> tuple[str, int]:
        try:
            padded = cursor + "=" * (-len(cursor) % 4)
            data = json.loads(base64.urlsafe_b64decode(padded.encode()))
            snapshot, offset = data["s"], data["o"]
            if not isinstance(snapshot, str) or not isinstance(offset, int) or offset < 0:
                raise ValueError
            return snapshot, offset
        except Exception as exc:  # noqa: BLE001
            raise ValidationFailed("Invalid cursor") from exc
