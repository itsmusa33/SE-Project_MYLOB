"""Interest affinity model (FR-01, FR-19, FR-20)."""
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
    """Rules for changing and decaying affinity per SRS FR-01, FR-19, and FR-20."""

    deltas: Mapping[InteractionType, float] = field(default_factory=_default_deltas)
    seed_affinity: float = 0.6          # FR-01: explicit onboarding tags
    daily_decay: float = 0.99           # FR-20: daily decay factor (0.99^N)
    explicit_floor: float = 0.3         # FR-01 / FR-20: explicit tags never decay below 0.3
    click_cooldown_seconds: int = 600   # FR-19: one CLICK affinity update per 10 minutes

    def delta_for(self, interaction_type: InteractionType) -> float:
        """FR-19: affinity increment for the interaction type (0.0 for IMPRESSION)."""
        return self.deltas.get(interaction_type, 0.0)  # IMPRESSION -> 0.0

    def clamp(self, value: float) -> float:
        """Clamp affinity to [0.0, 1.0] (FR-20) and round to DB precision NUMERIC(4,3)."""
        return round(min(1.0, max(0.0, value)), 3)

    def decayed(self, value: float, days: float, is_explicit: bool) -> float:
        """FR-20 / FR-01: apply 0.99^days decay while preserving the 0.3 explicit floor."""
        result = value * (self.daily_decay ** max(days, 0.0))
        if is_explicit:
            result = max(result, min(value, self.explicit_floor))
        return result

    def current(self, interest: UserInterest, now: datetime) -> float:
        """FR-20: lazily decayed affinity at `now` using N = integer full days since updated_at."""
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
