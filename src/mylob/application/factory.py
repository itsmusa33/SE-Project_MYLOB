"""Composition helpers: build strategies, pipeline and event bus from FeedConfig."""
from __future__ import annotations

from mylob.domain.model.values import ScoringWeights
from mylob.domain.ports.repositories import (
    InteractionRepository, PostRepository, SeenPostRepository, TrendingRepository,
    UserInterestRepository,
)
from mylob.domain.ranking.filters import (
    AuthorDiversityFilter, CategoryDiversityFilter, ColdStartFallbackFilter, FeedFilter,
    SeenPostFilter,
)
from mylob.domain.ranking.pipeline import FeedPipeline
from mylob.domain.ranking.retriever import CandidateRetriever
from mylob.domain.ranking.scorer import RelevanceScorer
from mylob.domain.ranking.strategies import (
    RankingStrategy, RecencyOnlyStrategy, WeightedLinearStrategy,
)
from .config import FeedConfig
from .event_bus import EventBus
from .observers import (
    AffinityUpdater, EngagementCounter, InteractionLogger, SeenTracker,
)


class RankingStrategyFactory:
    """NFR-06: switch algorithms by configuration, no controller/service change."""

    def create(self, name: str, weights: ScoringWeights, half_life_hours: float) -> RankingStrategy:
        if name == "weighted_linear":
            return WeightedLinearStrategy(weights, half_life_hours)
        if name == "recency_only":
            return RecencyOnlyStrategy(half_life_hours)
        raise ValueError(f"Unknown ranking strategy '{name}'")


def build_pipeline(
    config: FeedConfig, post_repo: PostRepository, trending_repo: TrendingRepository,
    seen_repo: SeenPostRepository,
) -> FeedPipeline:
    strategy = RankingStrategyFactory().create(
        config.strategy_name, config.weights, config.half_life_hours)
    available: dict[str, FeedFilter] = {
        "cold_start": ColdStartFallbackFilter(post_repo, trending_repo, config.cold_start_per_hub),
        "seen": SeenPostFilter(seen_repo, config.seen_window_days),
        "category": CategoryDiversityFilter(config.category_max_consecutive),
        "author": AuthorDiversityFilter(config.author_max_per_20),
    }
    unknown = [n for n in config.filter_order if n not in available]
    if unknown:
        raise ValueError(f"Unknown filters in filter_order: {unknown}")
    return FeedPipeline(
        CandidateRetriever(post_repo, trending_repo, config.limits),
        RelevanceScorer(strategy),
        [available[n] for n in config.filter_order],
    )


def build_event_bus(
    config: FeedConfig, post_repo: PostRepository, interest_repo: UserInterestRepository,
    interaction_repo: InteractionRepository, seen_repo: SeenPostRepository,
    *, synchronous: bool = False,
) -> EventBus:
    bus = EventBus(synchronous=synchronous)
    # Order matters: the logger runs first and flags duplicates for the others.
    bus.subscribe(InteractionLogger(interaction_repo))
    bus.subscribe(AffinityUpdater(post_repo, interest_repo, interaction_repo, config.affinity))
    bus.subscribe(SeenTracker(seen_repo))
    bus.subscribe(EngagementCounter(post_repo))
    return bus
