"""In-memory implementations of every repository port (NFR-05: no database needed)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from mylob.domain.model.affinity import UserInterest
from mylob.domain.model.entities import CreatedPost, NewPost, Topic, UserAccount
from mylob.domain.model.enums import HubCategory, InteractionType
from mylob.domain.model.values import PostCandidate
from mylob.domain.ports import repositories as ports

TOGGLE = {InteractionType.LIKE, InteractionType.BOOKMARK}
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


@dataclass
class PostRow:
    id: int
    author_id: int
    hub: HubCategory
    title: str
    created_at: datetime
    tags: frozenset[int] = frozenset()
    likes: int = 0
    comments: int = 0
    bookmarks: int = 0
    deleted: bool = False
    metadata: Optional[dict] = None


@dataclass
class Store:
    users: dict[int, dict] = field(default_factory=dict)          # id -> {username, deleted, ...}
    posts: dict[int, PostRow] = field(default_factory=dict)
    follows: set[tuple[int, int]] = field(default_factory=set)
    interests: dict[tuple[int, int], UserInterest] = field(default_factory=dict)
    seen: dict[tuple[int, int], datetime] = field(default_factory=dict)
    interactions: list[tuple[int, int, InteractionType, datetime]] = field(default_factory=list)
    trending: list[int] = field(default_factory=list)
    topics: dict[int, Topic] = field(default_factory=dict)
    next_post_id: int = 1
    next_user_id: int = 1

    # -- test helpers --
    def add_user(self, username: str | None = None, deleted: bool = False) -> int:
        uid = self.next_user_id
        self.next_user_id += 1
        self.users[uid] = {"username": username or f"user{uid}", "deleted": deleted,
                           "email": f"user{uid}@example.com", "display_name": f"User {uid}",
                           "password_hash": "x", "onboarded": False}
        return uid

    def add_post(self, author_id: int, hub: HubCategory = HubCategory.PROJECTS, tags=(),
                 age_hours: float = 1.0, likes=0, comments=0, bookmarks=0, now: datetime = NOW) -> int:
        from datetime import timedelta
        pid = self.next_post_id
        self.next_post_id += 1
        self.posts[pid] = PostRow(pid, author_id, hub, f"Post {pid}",
                                  now - timedelta(hours=age_hours), frozenset(tags),
                                  likes, comments, bookmarks)
        return pid

    def add_topic(self, name: str) -> int:
        tid = len(self.topics) + 1
        self.topics[tid] = Topic(tid, name.lower(), name)
        return tid

    def candidate(self, row: PostRow) -> PostCandidate:
        return PostCandidate(
            post_id=row.id, author_id=row.author_id,
            author_username=self.users[row.author_id]["username"], hub_category=row.hub,
            title=row.title, created_at=row.created_at, tag_ids=row.tags,
            like_count=row.likes, comment_count=row.comments, bookmark_count=row.bookmarks,
            metadata=row.metadata)

    def active_posts(self):
        return [p for p in self.posts.values()
                if not p.deleted and not self.users[p.author_id]["deleted"]]


class MemPostRepository(ports.PostRepository):
    def __init__(self, store: Store): self.s = store

    def _query(self, user_id, since, limit, hub, pred):
        rows = [p for p in self.s.active_posts()
                if p.author_id != user_id and p.created_at >= since and pred(p)
                and (hub is None or p.hub == hub)]
        rows.sort(key=lambda p: (p.created_at, p.id), reverse=True)
        return [self.s.candidate(p) for p in rows[:limit]]

    def find_by_followed_authors(self, user_id, author_ids, since, limit, hub_filter):
        return self._query(user_id, since, limit, hub_filter, lambda p: p.author_id in author_ids)

    def find_by_topics(self, user_id, topic_ids, since, limit, hub_filter):
        return self._query(user_id, since, limit, hub_filter, lambda p: bool(p.tags & topic_ids))

    def find_by_ids(self, post_ids):
        return [self.s.candidate(p) for p in self.s.active_posts() if p.id in set(post_ids)]

    def find_newest_per_hub(self, user_id, per_hub):
        cutoff = NOW - timedelta(days=14)
        out = []
        for hub in HubCategory:
            rows = sorted(
                (
                    p for p in self.s.active_posts()
                    if p.hub == hub and p.author_id != user_id and p.created_at >= cutoff
                ),
                key=lambda p: (p.created_at, p.id), reverse=True,
            )
            out += [self.s.candidate(p) for p in rows[:per_hub]]
        return out

    def filter_active_ids(self, post_ids):
        active = {p.id for p in self.s.active_posts()}
        return [i for i in post_ids if i in active]

    def get_topic_ids(self, post_id):
        return self.s.posts[post_id].tags if post_id in self.s.posts else frozenset()

    def adjust_counter(self, post_id, interaction_type, delta):
        p = self.s.posts[post_id]
        attr = {InteractionType.LIKE: "likes", InteractionType.COMMENT: "comments",
                InteractionType.BOOKMARK: "bookmarks"}[interaction_type]
        setattr(p, attr, max(0, getattr(p, attr) + delta))

    def add(self, post: NewPost):
        pid = self.s.add_post(post.author_id, post.hub_category, post.topic_ids)
        self.s.posts[pid].title = post.title
        return CreatedPost(pid, self.s.posts[pid].created_at)


class MemUserInterestRepository(ports.UserInterestRepository):
    def __init__(self, store: Store): self.s = store

    def get_interests(self, user_id):
        return [i for (u, _), i in self.s.interests.items() if u == user_id]

    def replace_explicit(self, user_id, topic_ids, seed_affinity):
        now = NOW
        for (u, t), i in list(self.s.interests.items()):
            if u == user_id and i.is_explicit and t not in topic_ids:
                self.s.interests[(u, t)] = UserInterest(u, t, i.affinity, False, i.updated_at)
        for t in topic_ids:
            old = self.s.interests.get((user_id, t))
            aff = max(old.affinity, seed_affinity) if old else seed_affinity
            self.s.interests[(user_id, t)] = UserInterest(user_id, t, aff, True, now)

    def save_affinity(self, user_id, topic_id, affinity, touched_at):
        old = self.s.interests.get((user_id, topic_id))
        self.s.interests[(user_id, topic_id)] = UserInterest(
            user_id, topic_id, affinity, old.is_explicit if old else False, touched_at)


class MemFollowRepository(ports.FollowRepository):
    def __init__(self, store: Store): self.s = store
    def get_followee_ids(self, user_id): return frozenset(b for a, b in self.s.follows if a == user_id)
    def follow(self, follower_id, followee_id): self.s.follows.add((follower_id, followee_id))
    def unfollow(self, follower_id, followee_id): self.s.follows.discard((follower_id, followee_id))


class MemSeenPostRepository(ports.SeenPostRepository):
    def __init__(self, store: Store): self.s = store

    def filter_seen(self, user_id, post_ids, since):
        return frozenset(p for p in post_ids
                         if (user_id, p) in self.s.seen and self.s.seen[(user_id, p)] >= since)

    def mark_seen(self, user_id, post_id, seen_at): self.s.seen[(user_id, post_id)] = seen_at

    def purge_older_than(self, cutoff):
        old = [k for k, v in self.s.seen.items() if v < cutoff]
        for k in old:
            del self.s.seen[k]
        return len(old)


class MemTrendingRepository(ports.TrendingRepository):
    def __init__(self, store: Store): self.s = store

    def top(self, limit, hub_filter):
        active = {p.id: p for p in self.s.active_posts()}
        rows = [active[i] for i in self.s.trending if i in active
                and (hub_filter is None or active[i].hub == hub_filter)]
        return [self.s.candidate(p) for p in rows[:limit]]

    def refresh(self, window_hours, top_n):
        cutoff = NOW - timedelta(hours=window_hours)
        rows = sorted(
            (p for p in self.s.active_posts() if p.created_at >= cutoff),
            key=lambda p: (p.likes + 2 * p.comments + 3 * p.bookmarks, p.created_at, p.id),
            reverse=True,
        )
        self.s.trending = [p.id for p in rows[:top_n]]


class MemInteractionRepository(ports.InteractionRepository):
    def __init__(self, store: Store): self.s = store

    def add_if_absent(self, user_id, post_id, interaction_type, occurred_at):
        if interaction_type in TOGGLE and any(
                (u, p, t) == (user_id, post_id, interaction_type) for u, p, t, _ in self.s.interactions):
            return False
        self.s.interactions.append((user_id, post_id, interaction_type, occurred_at))
        return True

    def remove(self, user_id, post_id, interaction_type):
        for row in self.s.interactions:
            if row[:3] == (user_id, post_id, interaction_type):
                self.s.interactions.remove(row)
                return True
        return False

    def count_since(self, user_id, post_id, interaction_type, since, before):
        return sum(1 for u, p, t, at in self.s.interactions
                   if (u, p, t) == (user_id, post_id, interaction_type) and since <= at < before)


class MemUserRepository(ports.UserRepository):
    def __init__(self, store: Store): self.s = store

    def _acct(self, uid):
        u = self.s.users[uid]
        return UserAccount(uid, u["email"], u["username"], u["display_name"], u["password_hash"],
                           u["onboarded"])

    def add(self, email, username, display_name, password_hash):
        if any(u["email"].lower() == email.lower() or u["username"].lower() == username.lower()
               for u in self.s.users.values()):
            raise ports.DuplicateAccountError()
        uid = self.s.add_user(username)
        self.s.users[uid].update(email=email, display_name=display_name, password_hash=password_hash)
        return self._acct(uid)

    def get_by_email(self, email):
        for uid, u in self.s.users.items():
            if u["email"].lower() == email.lower() and not u["deleted"]:
                return self._acct(uid)
        return None

    def get_by_id(self, user_id):
        u = self.s.users.get(user_id)
        return self._acct(user_id) if u and not u["deleted"] else None

    def mark_onboarded(self, user_id, at): self.s.users[user_id]["onboarded"] = True


class MemTopicRepository(ports.TopicRepository):
    def __init__(self, store: Store): self.s = store
    def list_active(self): return list(self.s.topics.values())
    def active_ids_among(self, topic_ids): return frozenset(t for t in topic_ids if t in self.s.topics)


def build_world():
    """Convenience: store + all repos."""
    s = Store()
    return s, MemPostRepository(s), MemUserInterestRepository(s), MemFollowRepository(s), \
        MemSeenPostRepository(s), MemTrendingRepository(s), MemInteractionRepository(s)
