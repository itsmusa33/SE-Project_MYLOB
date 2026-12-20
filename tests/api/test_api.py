from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from mylob.api.security import JwtTokenService


def _register_and_login(
    client: TestClient, idx: int
) -> tuple[int, dict[str, str]]:
    email = f"user{idx}@example.com"
    username = f"user_{idx}"
    password = "password123"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "display_name": f"User {idx}",
            "password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    uid = reg.json()["id"]

    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return uid, {"Authorization": f"Bearer {token}"}


class TestAuthTopicsAndIsolation:
    def test_health_and_public_topics_and_401_guards_FR03_FR24_NFR11(
        self, client: TestClient
    ) -> None:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json() == {"status": "ok"}
        assert "X-Request-ID" in h.headers

        topics = client.get("/api/v1/topics")
        assert topics.status_code == 200
        assert len(topics.json()) == 10

        # Missing / invalid / expired JWT -> 401 on protected endpoints (FR-24)
        for path in ("/api/v1/users/me/interests", "/api/v1/feed"):
            assert client.get(path).status_code == 401
            assert client.get(path, headers={"Authorization": "Bearer bad.token.here"}).status_code == 401

        tokens: JwtTokenService = client.app.state.container.tokens
        expired = tokens.create_token(
            1, now=datetime.now(timezone.utc) - timedelta(hours=2)
        )
        assert (
            client.get(
                "/api/v1/feed", headers={"Authorization": f"Bearer {expired}"}
            ).status_code
            == 401
        )

    def test_register_login_validation_and_user_data_isolation_NFR08(
        self, client: TestClient
    ) -> None:
        uid_a, hdr_a = _register_and_login(client, 1)
        uid_b, hdr_b = _register_and_login(client, 2)
        assert uid_a != uid_b

        # Duplicate email -> 409; wrong password -> 401
        dup = client.post(
            "/api/v1/auth/register",
            json={
                "email": "USER1@example.com",
                "username": "unique_name",
                "display_name": "Dup",
                "password": "password123",
            },
        )
        assert dup.status_code == 409
        bad_login = client.post(
            "/api/v1/auth/login",
            json={"email": "user1@example.com", "password": "wrong-password"},
        )
        assert bad_login.status_code == 401

        # User A and User B have isolated interests and feeds (NFR-08)
        assert (
            client.put(
                "/api/v1/users/me/interests", json={"topic_ids": [1, 2, 3]}, headers=hdr_a
            ).status_code
            == 200
        )
        assert (
            client.put(
                "/api/v1/users/me/interests", json={"topic_ids": [4, 5, 6]}, headers=hdr_b
            ).status_code
            == 200
        )

        a_topics = {i["topic_id"] for i in client.get("/api/v1/users/me/interests", headers=hdr_a).json()}
        b_topics = {i["topic_id"] for i in client.get("/api/v1/users/me/interests", headers=hdr_b).json()}
        assert a_topics == {1, 2, 3}
        assert b_topics == {4, 5, 6}


class TestOnboardingFollowAndPosts:
    def test_interests_bounds_3_to_10_FR01_FR02(self, client: TestClient) -> None:
        _, hdr = _register_and_login(client, 1)

        assert (
            client.put("/api/v1/users/me/interests", json={"topic_ids": [1, 2]}, headers=hdr).status_code
            == 422
        )
        assert (
            client.put(
                "/api/v1/users/me/interests",
                json={"topic_ids": list(range(1, 12))},
                headers=hdr,
            ).status_code
            == 422
        )
        assert (
            client.put("/api/v1/users/me/interests", json={"topic_ids": [1, 2, 999]}, headers=hdr).status_code
            == 422
        )

        ok = client.put("/api/v1/users/me/interests", json={"topic_ids": [1, 2, 3]}, headers=hdr)
        assert ok.status_code == 200
        assert [(i["topic_id"], i["affinity"]) for i in ok.json()] == [
            (1, 0.6),
            (2, 0.6),
            (3, 0.6),
        ] 
        # Subsequent edit accepts 10 topics (FR-01)
        ten_topics = client.put(
            "/api/v1/users/me/interests",
            json={"topic_ids": list(range(1, 11))},
            headers=hdr,
        )
        assert ten_topics.status_code == 200, ten_topics.text
        assert len(ten_topics.json()) == 10
        assert {item["topic_id"] for item in ten_topics.json()} == set(range(1, 11))

        # Subsequent edit accepts 0 topics (FR-01)
        cleared = client.put(
            "/api/v1/users/me/interests",
            json={"topic_ids": []},
            headers=hdr,
        )
        assert cleared.status_code == 200
        assert cleared.json() == []

    def test_follow_idempotent_and_self_follow_422_FR05(self, client: TestClient) -> None:
        uid_a, hdr_a = _register_and_login(client, 1)
        uid_b, _ = _register_and_login(client, 2)

        assert client.post(f"/api/v1/users/{uid_a}/follow", headers=hdr_a).status_code == 422
        assert client.post("/api/v1/users/999999/follow", headers=hdr_a).status_code == 422

        assert client.post(f"/api/v1/users/{uid_b}/follow", headers=hdr_a).json() == {"following": True}
        assert client.post(f"/api/v1/users/{uid_b}/follow", headers=hdr_a).json() == {"following": True}
        assert client.delete(f"/api/v1/users/{uid_b}/follow", headers=hdr_a).json() == {"following": False}
        assert client.delete(f"/api/v1/users/{uid_b}/follow", headers=hdr_a).json() == {"following": False}

    def test_create_post_tag_limit_and_invalid_hub_422_FR07_FR08(self, client: TestClient) -> None:
        _, hdr = _register_and_login(client, 1)

        ok = client.post(
            "/api/v1/posts",
            json={
                "hub_category": "PROJECTS",
                "title": "My Project",
                "body": "Project body",
                "topic_ids": [1, 2, 3, 4, 5],
                "metadata": {"repo": "https://example.com"},
            },
            headers=hdr,
        )
        assert ok.status_code == 201

        too_many_tags = client.post(
            "/api/v1/posts",
            json={
                "hub_category": "PROJECTS",
                "title": "6 tags",
                "body": "Body",
                "topic_ids": [1, 2, 3, 4, 5, 6],
            },
            headers=hdr,
        )
        assert too_many_tags.status_code == 422

        bad_hub = client.post(
            "/api/v1/posts",
            json={
                "hub_category": "NOT_A_HUB",
                "title": "Bad hub",
                "body": "Body",
                "topic_ids": [1],
            },
            headers=hdr,
        )
        assert bad_hub.status_code == 422


class TestFeedAndInteractions:
    def test_feed_cold_start_limit_hub_pagination_expired_cursor_and_debug_FR09_FR20_FR22_FR23_E16_NFR12(
        self, make_client: Callable[..., TestClient]
    ) -> None:
        client = make_client(allow_feed_debug=True, cache_ttl_seconds=60)
        container = client.app.state.container

        _, hdr_author = _register_and_login(client, 1)
        _, hdr_cold = _register_and_login(client, 2)
        _, hdr_reader = _register_and_login(client, 3)

        # Author creates 25 posts across hubs
        for i in range(15):
            r = client.post(
                "/api/v1/posts",
                json={
                    "hub_category": "PROJECTS",
                    "title": f"Proj {i}",
                    "body": "Body",
                    "topic_ids": [1],
                },
                headers=hdr_author,
            )
            assert r.status_code == 201
        for i in range(10):
            r = client.post(
                "/api/v1/posts",
                json={
                    "hub_category": "COURSES",
                    "title": f"Course {i}",
                    "body": "Body",
                    "topic_ids": [2],
                },
                headers=hdr_author,
            )
            assert r.status_code == 201

        # limit > 50 -> 422 (FR-22)
        assert client.get("/api/v1/feed?limit=51", headers=hdr_cold).status_code == 422

        # Cold start (FR-20)
        cold = client.get("/api/v1/feed?limit=10", headers=hdr_cold)
        assert cold.status_code == 200
        assert cold.json()["mode"] == "cold_start"
        assert len(cold.json()["items"]) == 10
        assert cold.json()["items"][0]["score"] is None
        container.event_bus.drain()

        # Personalized reader with interests [1, 2, 3]
        assert (
            client.put("/api/v1/users/me/interests", json={"topic_ids": [1, 2, 3]}, headers=hdr_reader).status_code
            == 200
        )

        # Hub filter (FR-09)
        proj_feed = client.get("/api/v1/feed?hub=PROJECTS&limit=50", headers=hdr_reader)
        assert proj_feed.status_code == 200
        assert len(proj_feed.json()["items"]) == 15
        assert all(it["hub_category"] == "PROJECTS" for it in proj_feed.json()["items"])
        container.event_bus.drain()

        # Wait: clear seen_posts by using another reader for clean pagination check
        pager_id, hdr_pager = _register_and_login(client, 4)
        assert (
            client.put("/api/v1/users/me/interests", json={"topic_ids": [1, 2, 3]}, headers=hdr_pager).status_code
            == 200
        )

        seen_post_ids: list[int] = []
        cursor = None
        first_cursor = None
        while True:
            url = "/api/v1/feed?limit=10" + (f"&cursor={cursor}" if cursor else "")
            resp = client.get(url, headers=hdr_pager)
            assert resp.status_code == 200
            data = resp.json()
            assert data["mode"] == "personalized"
            seen_post_ids.extend(item["post_id"] for item in data["items"])
            cursor = data["next_cursor"]
            if first_cursor is None:
                first_cursor = cursor
            if cursor is None:
                break
        assert len(seen_post_ids) == 25
        assert len(set(seen_post_ids)) == 25

        # Expired / cleared cursor -> restarts from page 1 with cursor_expired=True (E16)
        container.feed_service._cache._data.clear()
        expired_resp = client.get(f"/api/v1/feed?limit=10&cursor={first_cursor}", headers=hdr_pager)
        assert expired_resp.status_code == 200
        assert expired_resp.json()["cursor_expired"] is True
        assert len(expired_resp.json()["items"]) > 0

        # Non-admin debug=true -> 403 in all environments (FR-17, FR-23)
        assert client.get("/api/v1/feed?limit=5&debug=true", headers=hdr_pager).status_code == 403

        # Admin JWT debug=true -> 200 with score breakdown even if allow_feed_debug=false
        strict_client = make_client(allow_feed_debug=False)
        admin_tok = strict_client.app.state.container.tokens.create_token(pager_id, role="admin")
        dbg = strict_client.get(
            "/api/v1/feed?limit=5&debug=true",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert dbg.status_code == 200
        first_item = dbg.json()["items"][0]
        assert first_item["score"] is not None
        assert first_item["breakdown"] is not None
        assert first_item["sources"] is not None
        strict_client.app.state.container.event_bus.drain()

    def test_interactions_202_counters_affinity_and_duplicate_like_FR25_FR28_FR30_E14(
        self, client: TestClient, api_engine: Engine
    ) -> None:
        container = client.app.state.container
        _, hdr_author = _register_and_login(client, 1)
        _, hdr_user = _register_and_login(client, 2)

        post_resp = client.post(
            "/api/v1/posts",
            json={
                "hub_category": "PROJECTS",
                "title": "Likeable Post",
                "body": "Body",
                "topic_ids": [1, 2],
            },
            headers=hdr_author,
        )
        assert post_resp.status_code == 201
        post_id = post_resp.json()["id"]

        # Invalid removal or unknown post -> 422 (FR-18)
        assert (
            client.post(
                "/api/v1/interactions",
                json={"post_id": post_id, "type": "CLICK", "remove": True},
                headers=hdr_user,
            ).status_code
            == 422
        )
        assert (
            client.request(
                "DELETE",
                "/api/v1/interactions",
                json={"post_id": post_id, "type": "CLICK"},
                headers=hdr_user,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/interactions",
                json={"post_id": 999999, "type": "LIKE"},
                headers=hdr_user,
            ).status_code
            == 422
        )

        # Duplicate LIKE returns 202, but counts only once in DB counters and affinity
        r1 = client.post("/api/v1/interactions", json={"post_id": post_id, "type": "LIKE"}, headers=hdr_user)
        r2 = client.post("/api/v1/interactions", json={"post_id": post_id, "type": "LIKE"}, headers=hdr_user)
        assert r1.status_code == 202
        assert r2.status_code == 202
        container.event_bus.drain()

        with api_engine.begin() as conn:
            likes = conn.execute(
                text("SELECT like_count FROM posts WHERE id = :p"), {"p": post_id}
            ).scalar_one()
            affs = conn.execute(
                text("SELECT topic_id, affinity FROM user_interests ORDER BY topic_id")
            ).fetchall()
        assert likes == 1
        assert [(r.topic_id, float(r.affinity)) for r in affs] == [(1, 0.05), (2, 0.05)]

        # DELETE /interactions removes LIKE and decrements counter back to 0 (FR-18)
        r3 = client.request(
            "DELETE",
            "/api/v1/interactions",
            json={"post_id": post_id, "type": "LIKE"},
            headers=hdr_user,
        )
        assert r3.status_code == 202
        container.event_bus.drain()
        with api_engine.begin() as conn:
            likes_after = conn.execute(
                text("SELECT like_count FROM posts WHERE id = :p"), {"p": post_id}
            ).scalar_one()
        assert likes_after == 0


        # DELETE BOOKMARK returns 202 (FR-18)
        bookmark = client.post(
            "/api/v1/interactions",
            json={"post_id": post_id, "type": "BOOKMARK"},
            headers=hdr_user,
        )
        assert bookmark.status_code == 202
        container.event_bus.drain()

        remove_bookmark = client.request(
            "DELETE",
            "/api/v1/interactions",
            json={"post_id": post_id, "type": "BOOKMARK"},
            headers=hdr_user,
        )
        assert remove_bookmark.status_code == 202
        container.event_bus.drain()

        # DELETE IMPRESSION returns 422 (FR-18)
        remove_impression = client.request(
            "DELETE",
            "/api/v1/interactions",
            json={"post_id": post_id, "type": "IMPRESSION"},
            headers=hdr_user,
        )
        assert remove_impression.status_code == 422

        # DELETE on a soft-deleted post returns 422 (FR-18)
        with api_engine.begin() as conn:
            conn.execute(
                text("UPDATE posts SET deleted_at = now() WHERE id = :p"),
                {"p": post_id},
            )

        remove_deleted_post = client.request(
            "DELETE",
            "/api/v1/interactions",
            json={"post_id": post_id, "type": "LIKE"},
            headers=hdr_user,
        )
        assert remove_deleted_post.status_code == 422

    # Day 4: An empty hub must still be personalized when the user has interests (FR-12)
    def test_empty_hub_keeps_personalized_mode_FR12(self, client: TestClient) -> None:
        _, hdr = _register_and_login(client, 1)

        interests = client.put(
            "/api/v1/users/me/interests",
            json={"topic_ids": [1, 2, 3]},
            headers=hdr,
        )
        assert interests.status_code == 200

        response = client.get("/api/v1/feed?hub=PROJECTS", headers=hdr)
        assert response.status_code == 200

        data = response.json()
        assert data["mode"] == "personalized"
        assert data["items"] == []
