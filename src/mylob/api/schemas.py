"""Pydantic request/response models (OpenAPI docs for the future React client, NFR-13)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from mylob.domain.model.enums import FeedMode, HubCategory, InteractionType


class RegisterIn(BaseModel):
    email: str
    username: str
    display_name: str
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    display_name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TopicOut(BaseModel):
    id: int
    slug: str
    name: str


class InterestsIn(BaseModel):
    topic_ids: list[int]


class InterestOut(BaseModel):
    topic_id: int
    affinity: float


class PostIn(BaseModel):
    hub_category: HubCategory
    title: str = Field(max_length=200)
    body: str
    topic_ids: list[int] = Field(default_factory=list, max_length=5)
    metadata: Optional[dict[str, Any]] = None


class PostCreatedOut(BaseModel):
    id: int
    created_at: datetime


class InteractionIn(BaseModel):
    post_id: int
    type: InteractionType
    remove: bool = False


class AuthorOut(BaseModel):
    id: int
    username: str


class ScoreBreakdownOut(BaseModel):
    interest: float
    recency: float
    engagement: float
    follow_affinity: float
    total: float


class FeedItemOut(BaseModel):
    post_id: int
    title: str
    hub_category: HubCategory
    tag_ids: list[int]
    author: AuthorOut
    created_at: datetime
    like_count: int
    comment_count: int
    bookmark_count: int
    metadata: Optional[dict[str, Any]] = None
    score: Optional[float] = None                      # only with ?debug=true (NFR-12)
    breakdown: Optional[ScoreBreakdownOut] = None
    sources: Optional[list[str]] = None


class FeedOut(BaseModel):
    items: list[FeedItemOut]
    next_cursor: Optional[str]
    mode: FeedMode
    recycled: bool = False
    cursor_expired: bool = False
