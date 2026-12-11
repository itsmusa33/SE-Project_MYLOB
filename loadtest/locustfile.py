"""Locust load test for MYLOB Personalized Feed (NFR-01 / NFR-02).

50 concurrent users, 5 minutes, 80% GET /api/v1/feed (with cursor pagination)
and 20% POST /api/v1/interactions. Tokens minted with JwtTokenService.
"""
from __future__ import annotations

import os
import random

from locust import FastHttpUser, between, task

from mylob.api.security import JwtTokenService
from mylob.domain.model.enums import HubCategory, InteractionType

_JWT_SECRET = os.environ.get("MYLOB_JWT_SECRET") or "dev-only-secret-change-me-0123456789abcdef"
_JWT_TTL = int(os.environ.get("MYLOB_JWT_TTL_MINUTES", "60"))
_TOKEN_SVC = JwtTokenService(_JWT_SECRET, _JWT_TTL)
_HUBS = tuple(h.value for h in HubCategory)
_INTERACTION_TYPES = (
    InteractionType.CLICK.value,
    InteractionType.LIKE.value,
    InteractionType.COMMENT.value,
    InteractionType.BOOKMARK.value,
)


class MylobFeedUser(FastHttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self) -> None:
        self.user_id = random.randint(1, 5000)
        token = _TOKEN_SVC.create_token(self.user_id)
        self.headers = {"Authorization": f"Bearer {token}"}
        self.next_cursor: str | None = None
        self.known_post_ids: list[int] = []

    @task(4)
    def get_feed(self) -> None:
        params: dict[str, object] = {"limit": 20}
        if self.next_cursor and random.random() < 0.5:
            params["cursor"] = self.next_cursor
        elif random.random() < 0.2:
            params["hub"] = random.choice(_HUBS)

        with self.client.get(
            "/api/v1/feed",
            params=params,
            headers=self.headers,
            name="/api/v1/feed",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"HTTP {resp.status_code}: {resp.text[:200]}")
                self.next_cursor = None
                return
            payload = resp.json()
            self.next_cursor = payload.get("next_cursor")
            items = payload.get("items") or []
            if items:
                self.known_post_ids = [item["post_id"] for item in items]

    @task(1)
    def post_interaction(self) -> None:
        post_id = (
            random.choice(self.known_post_ids)
            if self.known_post_ids
            else random.randint(1, 50000)
        )
        itype = random.choice(_INTERACTION_TYPES)
        with self.client.post(
            "/api/v1/interactions",
            json={"post_id": post_id, "type": itype, "remove": False},
            headers=self.headers,
            name="/api/v1/interactions",
            catch_response=True,
        ) as resp:
            if resp.status_code != 202:
                resp.failure(f"HTTP {resp.status_code}: {resp.text[:200]}")
