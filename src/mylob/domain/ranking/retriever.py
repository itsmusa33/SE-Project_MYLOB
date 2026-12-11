"""Stage 1: candidate generation (FR-10..FR-13)."""
from __future__ import annotations

from datetime import timedelta

from ..model.enums import CandidateSource
from ..model.values import CandidateLimits, FeedRequest, PostCandidate
from ..ports.repositories import PostRepository, TrendingRepository


class CandidateRetriever:
    def __init__(
        self, post_repo: PostRepository, trending_repo: TrendingRepository,
        limits: CandidateLimits | None = None,
    ) -> None:
        self._posts = post_repo
        self._trending = trending_repo
        self._limits = limits or CandidateLimits()

    def retrieve(self, request: FeedRequest) -> list[PostCandidate]:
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

        trending = self._trending.top(lim.trending_limit, request.hub_filter)
        return self._merge(request.user_id, followed, interest, trending)

    def _merge(
        self, user_id: int, followed: list[PostCandidate], interest: list[PostCandidate],
        trending: list[PostCandidate],
    ) -> list[PostCandidate]:
        """Deduplicate by post_id (FR-11), union the sources, enforce the total cap (FR-12).

        When more than `total_cap` unique posts exist we take the three source lists
        round-robin so no single source starves the others.
        """
        by_id: dict[int, PostCandidate] = {}
        queues: list[list[int]] = []
        for source, items in (
            (CandidateSource.FOLLOWED, followed),
            (CandidateSource.INTEREST, interest),
            (CandidateSource.TRENDING, trending),
        ):
            queue: list[int] = []
            for c in items:
                if c.author_id == user_id:
                    continue
                existing = by_id.get(c.post_id)
                if existing is None:
                    by_id[c.post_id] = c.with_sources({source})
                    queue.append(c.post_id)
                else:
                    by_id[c.post_id] = existing.with_sources({source})
            queues.append(queue)

        chosen: list[int] = []
        cap = self._limits.total_cap
        depth = 0
        while len(chosen) < cap and any(depth < len(q) for q in queues):
            for q in queues:
                if depth < len(q) and len(chosen) < cap:
                    chosen.append(q[depth])
            depth += 1
        return [by_id[pid] for pid in chosen]
