"""Plain entities used by the account/content use cases."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Optional

from .enums import HubCategory


@dataclass(frozen=True)
class UserAccount:
    id: int
    email: str
    username: str
    display_name: str
    password_hash: str
    onboarding_completed: bool = False


@dataclass(frozen=True)
class Topic:
    id: int
    slug: str
    name: str


@dataclass(frozen=True)
class NewPost:
    author_id: int
    hub_category: HubCategory
    title: str
    body: str
    topic_ids: frozenset[int]
    metadata: Optional[Mapping[str, object]] = None


@dataclass(frozen=True)
class CreatedPost:
    id: int
    created_at: datetime
