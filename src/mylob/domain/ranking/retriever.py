"""Stage 1: candidate generation (FR-06, FR-07, NFR-04)."""
from __future__ import annotations

import logging
from datetime import timedelta

from ..model.enums import CandidateSource
from ..model.values import CandidateLimits, FeedRequest, PostCandidate
from ..ports.repositories import PostRepository, TrendingRepository

logger = logging.getLogger(__name__)


class CandidateRetriever:
    """FR-06, NFR-04: stage-1 candidate retriever pulling followed-author,
    topic-affinity, and 72h trending candidates while degrading gracefully on
    trending storage errors.
    """

    def __init__(
        self, post_repo: PostRepository, trending_repo: TrendingRepository,
        limits: CandidateLimits | None = None,
    ) -> None:
        self._posts = post_repo
        self._trending = trending_repo
        self._limits = limits or CandidateLimits()

    def retrieve(self, request: FeedRequest) -> list[PostCandidate]:
        """Fetch candidates within the 30-day window across followed authors,
        positive-affinity topics, and trending, excluding own posts and
        capping at 500 in priority order (FR-06, NFR-04).
        """
        lim = self._limits
        since = request.now - timedelta(days=lim.window_days)
        profile = request.profile

        followed: list[PostCandidate] = []
        if profile.followee_ids:
            followed = self._posts.find_by_followed_authors(
                request.user_id, profile.followee_ids, since, lim.followed_limit, request.hub_filter)

        interest: list[PostCandidate] = []
        topics = profile.affinities.topic_ids()
        if topics:
            interest = self._posts.find_by_topics(
                request.user_id, topics, since, lim.interest_limit, request.hub_filter)

        try:
            trending = self._trending.top(lim.trending_limit, request.hub_filter)
        except Exception:  # noqa: BLE001 - NFR-04: feed stays 200 when trending storage fails
            logger.warning("trending lookup failed; continuing without trending", exc_info=True)
            trending = []
        return self._merge(request.user_id, followed, interest, trending)

    def _merge(
        self, user_id: int, followed: list[PostCandidate], interest: list[PostCandidate],
        trending: list[PostCandidate],
    ) -> list[PostCandidate]:
        """Deduplicate by post_id, union sources, and keep at most `total_cap` in order:
        followed, interest, trending, then newest first (FR-06).
        """
        by_id: dict[int, PostCandidate] = {}
        buckets: list[list[int]] = []
        for source, items in (
            (CandidateSource.FOLLOWED, followed),
            (CandidateSource.INTEREST, interest),
            (CandidateSource.TRENDING, trending),
        ):
            ordered = sorted(
                items,
                key=lambda c: (c.created_at.timestamp(), c.post_id),
                reverse=True,
            )
            bucket: list[int] = []
            for c in ordered:
                if c.author_id == user_id:
                    continue
                existing = by_id.get(c.post_id)
                if existing is None:
                    by_id[c.post_id] = c.with_sources({source})
                    bucket.append(c.post_id)
                else:
                    by_id[c.post_id] = existing.with_sources({source})
            buckets.append(bucket)

        chosen: list[int] = []
        cap = self._limits.total_cap
        for bucket in buckets:
            for pid in bucket:
                if len(chosen) >= cap:
                    return [by_id[i] for i in chosen]
                chosen.append(pid)
        return [by_id[i] for i in chosen]
