"""Immutable value objects flowing through the feed pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Mapping, Optional

from .affinity import AffinityProfile
from .enums import CandidateSource, FeedMode, HubCategory


@dataclass(frozen=True, slots=True)
class PostCandidate:
    post_id: int
    author_id: int
    author_username: str
    hub_category: HubCategory
    title: str
    created_at: datetime
    tag_ids: frozenset[int] = frozenset()
    like_count: int = 0
    comment_count: int = 0
    bookmark_count: int = 0
    metadata: Optional[Mapping[str, object]] = None
    sources: frozenset[CandidateSource] = frozenset()

    @property
    def engagement_raw(self) -> int:
        """Mirrors posts.engagement_raw: likes + 2*comments + 3*bookmarks."""
        return self.like_count + 2 * self.comment_count + 3 * self.bookmark_count

    def with_sources(self, extra: frozenset[CandidateSource] | set[CandidateSource]) -> "PostCandidate":
        return replace(self, sources=self.sources | frozenset(extra))


@dataclass(frozen=True, slots=True)
class ScoreBreakdown:
    interest: float
    recency: float
    engagement: float
    follow_affinity: float
    total: float

    @classmethod
    def zero(cls) -> "ScoreBreakdown":
        return cls(0.0, 0.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True, slots=True)
class ScoredPost:
    candidate: PostCandidate
    breakdown: ScoreBreakdown

    @property
    def score(self) -> float:
        return self.breakdown.total


@dataclass(frozen=True)
class UserProfile:
    user_id: int
    affinities: AffinityProfile = field(default_factory=AffinityProfile)
    followee_ids: frozenset[int] = frozenset()
    has_history: bool = False  # learned (implicit) affinity exists

    def is_cold_start(self) -> bool:
        """No interests, no follows, no history (FR-20)."""
        return not self.affinities.topic_ids() and not self.followee_ids and not self.has_history


@dataclass(frozen=True)
class FeedRequest:
    user_id: int
    limit: int
    hub_filter: Optional[HubCategory]
    now: datetime
    profile: UserProfile


@dataclass(frozen=True)
class FeedState:
    """The 'pipe' in Pipes and Filters: what each FeedFilter receives and returns."""

    request: FeedRequest
    posts: tuple[ScoredPost, ...]
    mode: FeedMode = FeedMode.PERSONALIZED
    recycled: bool = False


@dataclass(frozen=True)
class StageTimings:
    candidate_ms: float = 0.0
    scoring_ms: float = 0.0
    rerank_ms: float = 0.0

    @property
    def total_ms(self) -> float:
        return self.candidate_ms + self.scoring_ms + self.rerank_ms


@dataclass(frozen=True)
class FeedResult:
    items: tuple[ScoredPost, ...]
    mode: FeedMode = FeedMode.PERSONALIZED
    recycled: bool = False
    timings: StageTimings = field(default_factory=StageTimings)
    candidate_count: int = 0
    total_ranked: int = 0
    snapshot_id: str = ""
    next_offset: Optional[int] = None
    next_cursor: Optional[str] = None
    cursor_expired: bool = False

    def page(self, offset: int, limit: int) -> "FeedResult":
        window = self.items[offset : offset + limit]
        nxt = offset + limit if offset + limit < len(self.items) else None
        return replace(self, items=window, next_offset=nxt)


@dataclass(frozen=True)
class ScoringContext:
    profile: UserProfile
    now: datetime
    max_engagement: int


@dataclass(frozen=True)
class ScoringWeights:
    """SRS Section 2 defaults. Validated at construction (FR-15)."""

    w_interest: float = 0.40
    w_recency: float = 0.25
    w_engagement: float = 0.20
    w_follow: float = 0.15

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        parts = (self.w_interest, self.w_recency, self.w_engagement, self.w_follow)
        if any(w < 0 for w in parts):
            raise ValueError("Ranking weights must be non-negative")
        if abs(sum(parts) - 1.0) > 1e-6:
            raise ValueError(f"Ranking weights must sum to 1.0 (got {sum(parts):.6f})")


@dataclass(frozen=True)
class CandidateLimits:
    followed_limit: int = 300
    interest_limit: int = 300
    trending_limit: int = 100
    window_days: int = 14
    total_cap: int = 500
