"""Stage 2: relevance scoring (O(C) scoring + O(C log C) sort)."""
from __future__ import annotations

from ..model.values import FeedRequest, PostCandidate, ScoredPost, ScoringContext
from .strategies import RankingStrategy


class RelevanceScorer:
    def __init__(self, strategy: RankingStrategy) -> None:
        self._strategy = strategy

    def score_all(self, candidates: list[PostCandidate], request: FeedRequest) -> list[ScoredPost]:
        ctx = self._build_context(candidates, request)
        scored = [ScoredPost(c, self._strategy.score(c, ctx)) for c in candidates]
        return self._order(scored)

    @staticmethod
    def _build_context(candidates: list[PostCandidate], request: FeedRequest) -> ScoringContext:
        e_max = max((c.engagement_raw for c in candidates), default=0)
        return ScoringContext(profile=request.profile, now=request.now, max_engagement=e_max)

    @staticmethod
    def _order(posts: list[ScoredPost]) -> list[ScoredPost]:
        """FR-16: score desc, then created_at desc, then post_id desc (deterministic)."""
        return sorted(
            posts,
            key=lambda s: (-s.score, -s.candidate.created_at.timestamp(), -s.candidate.post_id),
        )
