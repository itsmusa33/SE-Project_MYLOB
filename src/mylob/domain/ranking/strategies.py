"""Strategy pattern: swappable ranking algorithms (FR-07, FR-08, NFR-05).

Every component is normalised to [0, 1] so the weights are directly comparable.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod

from ..model.values import PostCandidate, ScoreBreakdown, ScoringContext, ScoringWeights


def recency_component(candidate: PostCandidate, ctx: ScoringContext, half_life_hours: float) -> float:
    """FR-08: exponential time decay 0.5 ** (age_hours / half_life) with 48h default half-life. O(1)."""
    age_hours = max((ctx.now - candidate.created_at).total_seconds() / 3600.0, 0.0)
    return 0.5 ** (age_hours / half_life_hours)


class RankingStrategy(ABC):
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def score(self, candidate: PostCandidate, ctx: ScoringContext) -> ScoreBreakdown: ...


class WeightedLinearStrategy(RankingStrategy):
    """FR-07, FR-08: Score = w1*Interest + w2*Recency + w3*Engagement + w4*FollowAffinity."""

    def __init__(self, weights: ScoringWeights | None = None, half_life_hours: float = 48.0) -> None:
        if half_life_hours <= 0:
            raise ValueError("half_life_hours must be positive")
        self._weights = weights or ScoringWeights()
        self._half_life = half_life_hours

    def name(self) -> str:
        return "weighted_linear"

    def score(self, candidate: PostCandidate, ctx: ScoringContext) -> ScoreBreakdown:
        interest = self._interest_match(candidate, ctx)
        recency = recency_component(candidate, ctx, self._half_life)
        engagement = self._engagement(candidate, ctx)
        follow = self._follow_affinity(candidate, ctx)
        w = self._weights
        total = (
            w.w_interest * interest + w.w_recency * recency
            + w.w_engagement * engagement + w.w_follow * follow
        )
        return ScoreBreakdown(interest, recency, engagement, follow, total)

    @staticmethod
    def _interest_match(candidate: PostCandidate, ctx: ScoringContext) -> float:
        """FR-08: average affinity over the post's topic tags; 0.0 when the post has no tags."""
        if not candidate.tag_ids:
            return 0.0
        total = sum(ctx.profile.affinities.affinity_for(t) for t in candidate.tag_ids)
        return min(1.0, total / len(candidate.tag_ids))

    @staticmethod
    def _engagement(candidate: PostCandidate, ctx: ScoringContext) -> float:
        """FR-08: log-damped engagement ln(1+raw) / ln(1+E_max); 0.0 when max engagement is 0."""
        if ctx.max_engagement <= 0:
            return 0.0
        value = math.log1p(candidate.engagement_raw) / math.log1p(ctx.max_engagement)
        return min(1.0, max(0.0, value))

    @staticmethod
    def _follow_affinity(candidate: PostCandidate, ctx: ScoringContext) -> float:
        """FR-08: binary 1.0 when candidate author is followed by the viewer, else 0.0."""
        return 1.0 if candidate.author_id in ctx.profile.followee_ids else 0.0


class RecencyOnlyStrategy(RankingStrategy):
    """Newest-first with exponential decay. Useful baseline / A-B comparison."""

    def __init__(self, half_life_hours: float = 48.0) -> None:
        if half_life_hours <= 0:
            raise ValueError("half_life_hours must be positive")
        self._half_life = half_life_hours

    def name(self) -> str:
        return "recency_only"

    def score(self, candidate: PostCandidate, ctx: ScoringContext) -> ScoreBreakdown:
        r = recency_component(candidate, ctx, self._half_life)
        return ScoreBreakdown(0.0, r, 0.0, 0.0, r)
