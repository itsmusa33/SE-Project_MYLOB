from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .enums import InteractionType


@dataclass
class PostInteractedEvent:
    """Published after a member interacts with a post (FR-25, FR-27).

    Deliberately mutable: the first observer (InteractionLogger) calls
    mark_duplicate() when a repeated LIKE/BOOKMARK (or a removal of something that
    was never there) is detected, so later observers skip it (E14).
    """

    user_id: int
    post_id: int
    interaction_type: InteractionType
    occurred_at: datetime
    is_removal: bool = False
    is_duplicate: bool = False

    def mark_duplicate(self) -> None:
        self.is_duplicate = True
