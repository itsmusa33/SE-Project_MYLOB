from __future__ import annotations

from dataclasses import dataclass, field

from mylob.domain.model.affinity import AffinityPolicy
from mylob.domain.model.values import CandidateLimits, ScoringWeights


@dataclass(frozen=True)
class FeedConfig:
    """All tunables in one place (FR-15, NFR-06). Defaults = SRS v1.0 baseline."""

    strategy_name: str = "weighted_linear"
    weights: ScoringWeights = field(default_factory=ScoringWeights)
    half_life_hours: float = 48.0
    limits: CandidateLimits = field(default_factory=CandidateLimits)
    affinity: AffinityPolicy = field(default_factory=AffinityPolicy)
    # Order matters (FR-21). Category runs before author so the author cap (a hard
    # per-page count) is the last word; see README "Design notes".
    filter_order: tuple[str, ...] = ("cold_start", "seen", "category", "author")
    seen_window_days: int = 7
    author_max_per_20: int = 3
    category_max_consecutive: int = 2
    cold_start_per_hub: int = 5
    cache_ttl_seconds: int = 60
    default_limit: int = 20
    max_limit: int = 50
    trending_top_n: int = 100
    trending_window_hours: int = 72
    trending_refresh_seconds: int = 600
