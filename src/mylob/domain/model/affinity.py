"""Interest affinity model (FR-04, FR-28, FR-29)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Mapping

from .enums import InteractionType


@dataclass(frozen=True, slots=True)
class UserInterest:
    user_id: int
    topic_id: int
    affinity: float
    is_explicit: bool
    updated_at: datetime


def _default_deltas() -> Mapping[InteractionType, float]:
    return {
        InteractionType.CLICK: 0.02,
        InteractionType.LIKE: 0.05,
        InteractionType.COMMENT: 0.08,
        InteractionType.BOOKMARK: 0.10,
    }


@dataclass(frozen=True)
class AffinityPolicy:
    """Rules for changing affinity. All values come from SRS v1.0."""

    deltas: Mapping[InteractionType, float] = field(default_factory=_default_deltas)
    seed_affinity: float = 0.6          # FR-01: explicit onboarding tags
    daily_decay: float = 0.99           # FR-29
    explicit_floor: float = 0.3         # FR-29: explicit tags never decay below this
    click_cooldown_seconds: int = 600   # E14: one CLICK affinity update / 10 minutes

    def delta_for(self, interaction_type: InteractionType) -> float:
        return self.deltas.get(interaction_type, 0.0)  # IMPRESSION -> 0.0

    def clamp(self, value: float) -> float:
        """Clamp to [0.0, 1.0] (FR-04) and round to the DB precision NUMERIC(4,3)."""
        return round(min(1.0, max(0.0, value)), 3)

    def decayed(self, value: float, days: float, is_explicit: bool) -> float:
        result = value * (self.daily_decay ** max(days, 0.0))
        if is_explicit:
            result = max(result, min(value, self.explicit_floor))
        return result

    def current(self, interest: UserInterest, now: datetime) -> float:
        """Lazily decayed affinity at `now` using N = full days since last_updated (FR-20)."""
        full_days = max(0, int((now - interest.updated_at).total_seconds() // 86400))
        return self.clamp(self.decayed(interest.affinity, full_days, interest.is_explicit))


@dataclass(frozen=True)
class AffinityProfile:
    values: Mapping[int, float] = field(default_factory=dict)

    def affinity_for(self, topic_id: int) -> float:
        return self.values.get(topic_id, 0.0)

    def topic_ids(self) -> frozenset[int]:
        return frozenset(t for t, v in self.values.items() if v > 0.0)

    @classmethod
    def from_interests(
        cls, interests: list[UserInterest], policy: AffinityPolicy, now: datetime
    ) -> "AffinityProfile":
        return cls({i.topic_id: policy.current(i, now) for i in interests})
