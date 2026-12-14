"""Stage 3: re-ranking filters (Pipes and Filters: FR-12 to FR-15, NFR-04, NFR-05). Each filter: FeedState -> FeedState."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import replace
from datetime import timedelta
import logging

from ..model.enums import CandidateSource, FeedMode, HubCategory
from ..model.values import FeedState, ScoreBreakdown, ScoredPost
from ..ports.repositories import PostRepository, SeenPostRepository, TrendingRepository

logger = logging.getLogger(__name__)


class FeedFilter(ABC):
    @abstractmethod
    def apply(self, state: FeedState) -> FeedState: ...


class SeenPostFilter(FeedFilter):
    """FR-15, NFR-04: drop posts seen within the 7-day window. If all candidates
    would be filtered out, keep them and flag `recycled=True`; if seen-post
    storage fails, log and pass candidates through unchanged (degraded mode).
    """

    def __init__(self, seen_repo: SeenPostRepository, window_days: int = 7) -> None:
        self._seen = seen_repo
        self._window_days = window_days

    def apply(self, state: FeedState) -> FeedState:
        if not state.posts:
            return state
        since = state.request.now - timedelta(days=self._window_days)
        ids = [p.candidate.post_id for p in state.posts]
        try:
            seen = self._seen.filter_seen(state.request.user_id, ids, since)
        except Exception:  # noqa: BLE001 - NFR-04: feed stays 200 when seen storage fails
            logger.warning("seen-post lookup failed; skipping seen filter", exc_info=True)
            return state
        unseen = tuple(p for p in state.posts if p.candidate.post_id not in seen)
        if unseen:
            return replace(state, posts=unseen)
        return replace(state, recycled=True)


class AuthorDiversityFilter(FeedFilter):
    """FR-13: at most `max_per_20` posts per author per 20-post block
    (ceil(limit / 20) * 3 per page). Surplus posts are deferred to later blocks,
    never dropped. Relaxes at the tail when no other authors remain."""

    def __init__(self, max_per_20: int = 3) -> None:
        self._max_per_20 = max_per_20

    def apply(self, state: FeedState) -> FeedState:
        block_size = 20
        cap = max(1, self._max_per_20)
        pending = deque(state.posts)
        out: list[ScoredPost] = []
        while pending:
            counts: dict[int, int] = {}
            chunk: list[ScoredPost] = []
            deferred: list[ScoredPost] = []
            while pending and len(chunk) < block_size:
                post = pending.popleft()
                author = post.candidate.author_id
                if counts.get(author, 0) < cap:
                    counts[author] = counts.get(author, 0) + 1
                    chunk.append(post)
                else:
                    deferred.append(post)
            if not pending and deferred and len(chunk) < block_size:
                chunk.extend(deferred)  # relax rather than drop
                deferred = []
            pending.extendleft(reversed(deferred))
            out.extend(chunk)
        return replace(state, posts=tuple(out))


class CategoryDiversityFilter(FeedFilter):
    """FR-13: no more than `max_consecutive` adjacent posts from the same hub.
    Pulls the earliest fitting post from later in the ranked list and relaxes
    only when no post from another hub remains.
    """

    def __init__(self, max_consecutive: int = 2) -> None:
        self._max = max_consecutive

    def apply(self, state: FeedState) -> FeedState:
        pending = list(state.posts)
        out: list[ScoredPost] = []
        while pending:
            idx = next((i for i, p in enumerate(pending) if self._allowed(out, p)), 0)
            out.append(pending.pop(idx))
        return replace(state, posts=tuple(out))

    def _allowed(self, out: list[ScoredPost], post: ScoredPost) -> bool:
        if len(out) < self._max:
            return True
        hub = post.candidate.hub_category
        return not all(p.candidate.hub_category == hub for p in out[-self._max:])


class ColdStartFallbackFilter(FeedFilter):
    """FR-12, FR-14, NFR-04: cold-start users (and empty non-filtered feeds)
    receive trending posts blended round-robin across hubs with the newest
    posts from the last 14 days per hub. Preserves `mode='personalized'` when a
    hub filter yields zero items; degrades gracefully if trending storage fails.
    """

    def __init__(
        self, post_repo: PostRepository, trending_repo: TrendingRepository,
        per_hub: int = 5, trending_limit: int = 50,
    ) -> None:
        self._posts = post_repo
        self._trending = trending_repo
        self._per_hub = per_hub
        self._trending_limit = trending_limit

    def apply(self, state: FeedState) -> FeedState:
        req = state.request
        if not (req.profile.is_cold_start() or not state.posts):
            return state

        cutoff = req.now - timedelta(days=14)
        pool: list[ScoredPost] = list(state.posts)
        known = {p.candidate.post_id for p in pool}
        extra = [
            c for c in self._posts.find_newest_per_hub(req.user_id, self._per_hub)
            if c.created_at >= cutoff
        ]
        if not pool:
            try:
                trending = list(self._trending.top(self._trending_limit, req.hub_filter))
            except Exception:  # noqa: BLE001 - NFR-04: degraded mode when trending unavailable
                logger.warning("cold-start trending lookup failed", exc_info=True)
                trending = []
            extra = trending + extra
        for c in extra:
            if c.post_id in known or c.author_id == req.user_id:
                continue
            if req.hub_filter and c.hub_category != req.hub_filter:
                continue
            known.add(c.post_id)
            pool.append(ScoredPost(c.with_sources({CandidateSource.FALLBACK}), ScoreBreakdown.zero()))

        groups: dict[HubCategory, list[ScoredPost]] = {h: [] for h in HubCategory}
        for p in pool:
            groups[p.candidate.hub_category].append(p)
        blended: list[ScoredPost] = []
        depth = 0
        while any(depth < len(g) for g in groups.values()):
            for hub in HubCategory:
                if depth < len(groups[hub]):
                    blended.append(groups[hub][depth])
            depth += 1
        mode = FeedMode.COLD_START if req.profile.is_cold_start() or blended else state.mode
        return replace(state, posts=tuple(blended), mode=mode)
