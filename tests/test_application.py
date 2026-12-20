import logging
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone

from mylob.application.cache import InMemoryFeedCache
from mylob.application.config import FeedConfig
from mylob.application.errors import Conflict, NotFound, Unauthorized, ValidationFailed
from mylob.application.event_bus import EventBus
from mylob.application.factory import build_event_bus, build_pipeline
from mylob.application.feed_service import FeedService
from mylob.application.observers import FeedObserver
from mylob.application.security import PasswordHasher
from mylob.application.user_service import UserService
from mylob.domain.model.affinity import UserInterest
from mylob.domain.model.enums import FeedMode, HubCategory, InteractionType
from mylob.domain.model.events import PostInteractedEvent
from tests.support.in_memory import (
    NOW, MemTopicRepository, MemUserRepository, build_world,
)

logging.disable(logging.CRITICAL)


class World:
    """Wires the real application services to in-memory repositories."""

    def __init__(self, config=None, clock=lambda: NOW):
        self.cfg = config or FeedConfig()
        (self.s, self.posts, self.interests, self.follows, self.seen,
         self.trend, self.inter) = build_world()
        self.clock = clock
        self.bus = build_event_bus(self.cfg, self.posts, self.interests, self.inter, self.seen,
                                   synchronous=True)
        self.pipeline = build_pipeline(self.cfg, self.posts, self.trend, self.seen)
        self.cache = InMemoryFeedCache()
        self.feed = FeedService(self.pipeline, self.cache, self.interests, self.follows, self.posts,
                                self.bus, self.cfg, clock)
        self.users = MemUserRepository(self.s)
        self.topics = MemTopicRepository(self.s)
        self.svc = UserService(self.users, self.topics, self.interests, self.follows, self.posts,
                               PasswordHasher(n=2**10), self.cfg.affinity, clock)


class PipelineEndToEnd(unittest.TestCase):
    def setUp(self):
        self.w = World()
        s = self.w.s
        self.me, self.alice, self.bob = s.add_user(), s.add_user(), s.add_user()
        self.ai, self.web = s.add_topic("AI"), s.add_topic("Web")

    def test_personalised_ranking_prefers_interest_follow_and_fresh(self):
        s = self.w.s
        self.w.interests.replace_explicit(self.me, frozenset({self.ai}), 0.6)
        best = s.add_post(self.alice, tags=[self.ai], age_hours=1, likes=20)
        self.w.follows.follow(self.me, self.alice)
        stale = s.add_post(self.bob, tags=[self.web], age_hours=200, likes=0)
        page = self.w.feed.get_feed(self.me, limit=10)
        ids = [p.candidate.post_id for p in page.items]
        self.assertEqual(page.mode, FeedMode.PERSONALIZED)
        self.assertEqual(ids[0], best)
        self.assertNotIn(stale, ids[:1])

    def test_cold_start_user_gets_feed_with_mode_flag(self):         # E1
        s = self.w.s
        for hub in HubCategory:
            s.add_post(self.alice, hub=hub)
        page = self.w.feed.get_feed(self.me, limit=20)
        self.assertEqual(page.mode, FeedMode.COLD_START)
        self.assertEqual(len(page.items), 8)

    def test_user_with_interests_only_no_follows(self):               # E2
        self.w.interests.replace_explicit(self.me, frozenset({self.ai}), 0.6)
        pid = self.w.s.add_post(self.alice, tags=[self.ai])
        page = self.w.feed.get_feed(self.me)
        self.assertEqual([p.candidate.post_id for p in page.items], [pid])
        self.assertEqual(page.items[0].breakdown.follow_affinity, 0.0)

    def test_user_with_follows_only_no_interests(self):               # E3
        self.w.follows.follow(self.me, self.alice)
        pid = self.w.s.add_post(self.alice, tags=[self.ai])
        page = self.w.feed.get_feed(self.me)
        self.assertEqual(page.items[0].candidate.post_id, pid)
        self.assertEqual(page.items[0].breakdown.interest, 0.0)

    def test_recency_only_strategy_swap_changes_order(self):          # NFR-06
        s = self.w.s
        self.w.interests.replace_explicit(self.me, frozenset({self.ai}), 0.6)
        old_hot = s.add_post(self.alice, tags=[self.ai], age_hours=60, likes=500)
        fresh = s.add_post(self.bob, tags=[self.web], age_hours=0.5)
        self.w.follows.follow(self.me, self.alice)
        self.w.follows.follow(self.me, self.bob)
        weighted = [p.candidate.post_id for p in self.w.feed.get_feed(self.me).items]
        w2 = World(FeedConfig(strategy_name="recency_only"))
        w2.s, = (self.w.s,)
        w2.pipeline = build_pipeline(w2.cfg, self.w.posts, self.w.trend, self.w.seen)
        w2.feed = FeedService(w2.pipeline, InMemoryFeedCache(), self.w.interests, self.w.follows,
                              self.w.posts, self.w.bus, w2.cfg, lambda: NOW)
        recency = [p.candidate.post_id for p in w2.feed.get_feed(self.me).items]
        self.assertEqual(weighted[0], old_hot)
        self.assertEqual(recency[0], fresh)

    def test_unknown_strategy_or_filter_rejected(self):
        with self.assertRaises(ValueError):
            build_pipeline(FeedConfig(strategy_name="nope"), self.w.posts, self.w.trend, self.w.seen)
        with self.assertRaises(ValueError):
            build_pipeline(FeedConfig(filter_order=("seen", "bogus")), self.w.posts, self.w.trend, self.w.seen)


class FeedServiceBehaviour(unittest.TestCase):
    def setUp(self):
        self.w = World()
        s = self.w.s
        self.me, self.author = s.add_user(), s.add_user()
        self.ai = s.add_topic("AI")
        self.w.interests.replace_explicit(self.me, frozenset({self.ai}), 0.6)
        self.ids = [s.add_post(s.add_user(), tags=[self.ai], age_hours=i + 1) for i in range(45)]

    def test_pagination_has_no_repeats_or_gaps(self):                  # FR-23
        seen_ids, cursor = [], None
        while True:
            page = self.w.feed.get_feed(self.me, limit=10, cursor=cursor)
            seen_ids += [p.candidate.post_id for p in page.items]
            cursor = page.next_cursor
            if cursor is None:
                break
        self.assertEqual(len(seen_ids), 45)
        self.assertEqual(len(set(seen_ids)), 45)

    def test_limit_validation(self):                                    # FR-22
        for bad in (0, 51):
            with self.assertRaises(ValidationFailed):
                self.w.feed.get_feed(self.me, limit=bad)

    def test_garbage_cursor_rejected(self):
        with self.assertRaises(ValidationFailed):
            self.w.feed.get_feed(self.me, cursor="not-a-cursor")

    def test_cursor_after_cache_expiry_restarts_at_page_one(self):     # E16
        page1 = self.w.feed.get_feed(self.me, limit=10)
        self.w.cache._data.clear()
        page2 = self.w.feed.get_feed(self.me, limit=10, cursor=page1.next_cursor)
        self.assertTrue(page2.cursor_expired)
        self.assertEqual(len(page2.items), 10)

    def test_refresh_supersedes_older_cursor(self):
        first = self.w.feed.get_feed(self.me, limit=10)
        self.w.feed.get_feed(self.me, limit=10)        # new snapshot replaces the cache entry
        stale = self.w.feed.get_feed(self.me, limit=10, cursor=first.next_cursor)
        self.assertTrue(stale.cursor_expired)

    def test_impressions_mark_posts_seen_and_hide_them_on_next_load(self):   # FR-17 + stage 4
        page1 = self.w.feed.get_feed(self.me, limit=10)
        shown = {p.candidate.post_id for p in page1.items}
        self.assertTrue(all((self.me, pid) in self.w.s.seen for pid in shown))
        again = self.w.feed.get_feed(self.me, limit=10)       # page 1 recomputed
        self.assertTrue(shown.isdisjoint({p.candidate.post_id for p in again.items}))

    def test_deleted_post_filtered_at_read_time_on_cache_hit(self):   # E17
        page1 = self.w.feed.get_feed(self.me, limit=10)
        victim = self.w.s.posts[[p.candidate.post_id for p in page1.items][0]]
        nxt = page1.next_cursor
        doomed = [p.candidate.post_id for p in self.w.feed.get_feed(self.me, limit=10, cursor=nxt).items][0]
        self.w.s.posts[doomed].deleted = True
        page2 = self.w.feed.get_feed(self.me, limit=10, cursor=nxt)
        self.assertNotIn(doomed, [p.candidate.post_id for p in page2.items])

    def test_telemetry_failure_never_breaks_feed(self):               # FR-26
        class Exploding(EventBus):
            def publish(self, event): raise RuntimeError("queue down")
        svc = FeedService(self.w.pipeline, InMemoryFeedCache(), self.w.interests, self.w.follows,
                          self.w.posts, Exploding(), self.w.cfg, lambda: NOW)
        self.assertEqual(len(svc.get_feed(self.me, limit=5).items), 5)

    def test_hub_feed_only_returns_that_hub(self):                    # FR-09
        s = self.w.s
        pid = s.add_post(self.author, hub=HubCategory.COURSES, tags=[self.ai])
        page = self.w.feed.get_feed(self.me, hub_filter=HubCategory.COURSES)
        self.assertEqual([p.candidate.post_id for p in page.items], [pid])

    def test_diversity_in_final_first_page(self):                      # FR-18 / FR-19 end to end
        s = self.w.s
        prolific = s.add_user()
        for i in range(12):
            s.add_post(prolific, tags=[self.ai], age_hours=0.1, hub=HubCategory.PROJECTS, likes=50)
        page = self.w.feed.get_feed(self.me, limit=20)
        authors = [p.candidate.author_id for p in page.items]
        self.assertLessEqual(authors.count(prolific), 3)

    def test_trending_failure_keeps_personalized_feed_working(self):    # NFR-04
        class BrokenTrending:
            def top(self, limit, hub_filter):
                raise RuntimeError("trending unavailable")

        pipeline = build_pipeline(self.w.cfg, self.w.posts, BrokenTrending(), self.w.seen)
        svc = FeedService(pipeline, InMemoryFeedCache(), self.w.interests, self.w.follows,
                          self.w.posts, self.w.bus, self.w.cfg, lambda: NOW)
        page = svc.get_feed(self.me, limit=10)
        self.assertEqual(page.mode, FeedMode.PERSONALIZED)
        self.assertEqual(len(page.items), 10)

    def test_trending_failure_keeps_cold_start_feed_working(self):      # NFR-04
        class BrokenTrending:
            def top(self, limit, hub_filter):
                raise RuntimeError("trending unavailable")

        new_user = self.w.s.add_user()
        pipeline = build_pipeline(self.w.cfg, self.w.posts, BrokenTrending(), self.w.seen)
        svc = FeedService(pipeline, InMemoryFeedCache(), self.w.interests, self.w.follows,
                          self.w.posts, self.w.bus, self.w.cfg, lambda: NOW)
        page = svc.get_feed(new_user, limit=10)
        self.assertEqual(page.mode, FeedMode.COLD_START)
        self.assertGreater(len(page.items), 0)

    def test_seen_failure_keeps_personalized_feed_working(self):        # NFR-04
        class BrokenSeen:
            def filter_seen(self, user_id, post_ids, since):
                raise RuntimeError("seen storage down")

        pipeline = build_pipeline(self.w.cfg, self.w.posts, self.w.trend, BrokenSeen())
        svc = FeedService(pipeline, InMemoryFeedCache(), self.w.interests, self.w.follows,
                          self.w.posts, self.w.bus, self.w.cfg, lambda: NOW)
        page = svc.get_feed(self.me, limit=10)
        self.assertEqual(page.mode, FeedMode.PERSONALIZED)
        self.assertEqual(len(page.items), 10)

    def test_hub_and_global_cache_snapshots_are_isolated(self):         # FR-11, FR-12
        s = self.w.s
        for i in range(8):
            s.add_post(s.add_user(), hub=HubCategory.COURSES, tags=[self.ai], age_hours=10 + i)

        g1 = self.w.feed.get_feed(self.me, limit=5)
        h1 = self.w.feed.get_feed(self.me, limit=5, hub_filter=HubCategory.COURSES)
        self.assertIsNotNone(h1.next_cursor)

        g2 = self.w.feed.get_feed(self.me, limit=5, cursor=g1.next_cursor)
        self.assertFalse(g2.cursor_expired)
        self.assertEqual(len(g2.items), 5)
        self.assertTrue({p.candidate.post_id for p in g1.items}.isdisjoint(
            {p.candidate.post_id for p in g2.items}
        ))

        h2 = self.w.feed.get_feed(self.me, limit=5, hub_filter=HubCategory.COURSES, cursor=h1.next_cursor)
        self.assertFalse(h2.cursor_expired)
        courses_in_g1 = sum(1 for p in g1.items if p.candidate.hub_category == HubCategory.COURSES)
        self.assertEqual(len(h2.items), 8 - courses_in_g1 - len(h1.items))
        self.assertGreater(len(h2.items), 0)
        self.assertTrue(all(p.candidate.hub_category == HubCategory.COURSES for p in h2.items))
        self.assertTrue({p.candidate.post_id for p in h1.items}.isdisjoint(
            {p.candidate.post_id for p in h2.items}
        ))

        mismatched = self.w.feed.get_feed(self.me, limit=5, cursor=h1.next_cursor)
        self.assertTrue(mismatched.cursor_expired)


class Observers(unittest.TestCase):
    def setUp(self):
        self.w = World()
        s = self.w.s
        self.me, self.author = s.add_user(), s.add_user()
        self.ai = s.add_topic("AI")
        self.post = s.add_post(self.author, tags=[self.ai])

    def interact(self, t, removal=False, at=NOW):
        self.w.bus.publish(PostInteractedEvent(self.me, self.post, t, at, is_removal=removal))

    def affinity(self):
        return self.w.s.interests[(self.me, self.ai)].affinity

    def test_like_creates_affinity_and_counter(self):
        self.interact(InteractionType.LIKE)
        self.assertEqual(self.affinity(), 0.05)
        self.assertEqual(self.w.s.posts[self.post].likes, 1)

    def test_duplicate_like_is_idempotent(self):                       # FR-25 / FR-30 / E14
        self.interact(InteractionType.LIKE)
        self.interact(InteractionType.LIKE)
        self.assertEqual(self.w.s.posts[self.post].likes, 1)
        self.assertEqual(self.affinity(), 0.05)

    def test_unlike_decrements_floored_at_zero(self):
        self.interact(InteractionType.LIKE)
        self.interact(InteractionType.LIKE, removal=True)
        self.interact(InteractionType.LIKE, removal=True)               # nothing left to remove
        self.assertEqual(self.w.s.posts[self.post].likes, 0)

    def test_click_affinity_debounced_by_10_minute_index_lookup(self):   # E14
        """A CLICK only moves affinity if the same user had no CLICK on the same post in
        the preceding 10 minutes. Skipped clicks still extend the quiet period (debounce),
        because the check counts interaction rows, not earlier affinity updates."""
        self.interact(InteractionType.CLICK, at=NOW)
        self.interact(InteractionType.CLICK, at=NOW + timedelta(minutes=5))    # capped
        self.assertEqual(self.affinity(), 0.02)
        self.interact(InteractionType.CLICK, at=NOW + timedelta(minutes=11))   # still within 10 min of the +5 click
        self.assertEqual(self.affinity(), 0.02)
        self.interact(InteractionType.CLICK, at=NOW + timedelta(minutes=22))   # quiet for 11 min -> counts
        self.assertAlmostEqual(self.affinity(), 0.04, places=2)
        self.assertEqual(sum(1 for r in self.w.s.interactions if r[2] is InteractionType.CLICK), 4)  # all logged

    def test_click_debounce_exact_10_minute_boundary(self):
        self.interact(InteractionType.CLICK, at=NOW)
        self.assertEqual(self.affinity(), 0.02)
        # 9m59s later is inside the debounce window and extends it
        self.interact(InteractionType.CLICK, at=NOW + timedelta(minutes=9, seconds=59))
        self.assertEqual(self.affinity(), 0.02)
        # 19m58s is still 9m59s after the previous click -> still debounced
        self.interact(InteractionType.CLICK, at=NOW + timedelta(minutes=19, seconds=58))
        self.assertEqual(self.affinity(), 0.02)
        # 29m59s is 10m01s after the last click -> updates affinity
        self.interact(InteractionType.CLICK, at=NOW + timedelta(minutes=29, seconds=59))
        self.assertAlmostEqual(self.affinity(), 0.04, places=2)

    def test_impression_logged_and_seen_but_no_affinity(self):
        self.interact(InteractionType.IMPRESSION)
        self.assertNotIn((self.me, self.ai), self.w.s.interests)
        self.assertIn((self.me, self.post), self.w.s.seen)

    def test_affinity_clamped_at_one(self):                             # E13
        self.w.s.interests[(self.me, self.ai)] = UserInterest(self.me, self.ai, 0.98, False, NOW)
        self.interact(InteractionType.BOOKMARK)
        self.assertEqual(self.affinity(), 1.0)

    def test_affinity_update_preserves_explicit_flag(self):
        self.w.interests.replace_explicit(self.me, frozenset({self.ai}), 0.6)
        self.interact(InteractionType.COMMENT)
        row = self.w.s.interests[(self.me, self.ai)]
        self.assertTrue(row.is_explicit)
        self.assertEqual(row.affinity, 0.68)

    def test_record_interaction_validates(self):
        with self.assertRaises(ValidationFailed):
            self.w.feed.record_interaction(self.me, 9999, InteractionType.LIKE)
        with self.assertRaises(ValidationFailed):
            self.w.feed.record_interaction(self.me, self.post, InteractionType.CLICK, is_removal=True)
        self.w.feed.record_interaction(self.me, self.post, InteractionType.BOOKMARK)
        self.assertEqual(self.w.s.posts[self.post].bookmarks, 1)


class EventBusBehaviour(unittest.TestCase):
    def ev(self):
        return PostInteractedEvent(1, 1, InteractionType.CLICK, NOW)

    def test_observers_called_in_subscription_order(self):
        order = []
        class Rec(FeedObserver):
            def __init__(s, n): s.n = n
            def interested_in(s, e): return True
            def handle(s, e): order.append(s.n)
        bus = EventBus(synchronous=True)
        for n in "abc":
            bus.subscribe(Rec(n))
        bus.publish(self.ev())
        self.assertEqual(order, ["a", "b", "c"])

    def test_failing_observer_retried_then_isolated(self):               # FR-26
        calls = {"bad": 0, "good": 0}
        class Bad(FeedObserver):
            def interested_in(s, e): return True
            def handle(s, e): calls["bad"] += 1; raise RuntimeError("boom")
        class Good(FeedObserver):
            def interested_in(s, e): return True
            def handle(s, e): calls["good"] += 1
        bus = EventBus(synchronous=True, max_attempts=3)
        bus.subscribe(Bad()); bus.subscribe(Good())
        bus.publish(self.ev())
        self.assertEqual(calls, {"bad": 3, "good": 1})

    def test_transient_observer_failure_succeeds_on_retry(self):
        attempts = {"flaky": 0, "downstream": 0}

        class Flaky(FeedObserver):
            def interested_in(s, e): return True
            def handle(s, e):
                attempts["flaky"] += 1
                if attempts["flaky"] < 3:
                    raise RuntimeError("temporary error")

        class Downstream(FeedObserver):
            def interested_in(s, e): return True
            def handle(s, e):
                attempts["downstream"] += 1

        bus = EventBus(synchronous=True, max_attempts=3)
        bus.subscribe(Flaky()); bus.subscribe(Downstream())
        bus.publish(self.ev())
        self.assertEqual(attempts, {"flaky": 3, "downstream": 1})

    def test_critical_observer_failure_aborts_dispatch(self):
        seen = []
        class Crit(FeedObserver):
            critical = True
            def interested_in(s, e): return True
            def handle(s, e): raise RuntimeError("db down")
        class After(FeedObserver):
            def interested_in(s, e): return True
            def handle(s, e): seen.append(1)
        bus = EventBus(synchronous=True, max_attempts=2)
        bus.subscribe(Crit()); bus.subscribe(After())
        bus.publish(self.ev())
        self.assertEqual(seen, [])

    def test_async_publish_does_not_block_and_drains(self):
        done = threading.Event()
        class Slow(FeedObserver):
            def interested_in(s, e): return True
            def handle(s, e): time.sleep(0.05); done.set()
        bus = EventBus()
        bus.subscribe(Slow())
        bus.start()
        t0 = time.perf_counter()
        bus.publish(self.ev())
        self.assertLess(time.perf_counter() - t0, 0.02)                  # returned before handler finished
        bus.drain()
        self.assertTrue(done.is_set())
        bus.stop()


class UserServiceBehaviour(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.topics = [self.w.s.add_topic(n) for n in ("AI", "Web", "DB", "Net", "Sec")]
        self.u = self.w.svc.register("musa@example.com", "musa_1", "Musa", "password123").id
        self.v = self.w.svc.register("sam@example.com", "sam_2", "Sam", "password123").id

    def test_register_login_and_duplicates(self):
        self.assertEqual(self.w.svc.authenticate("musa@example.com", "password123").id, self.u)
        with self.assertRaises(Unauthorized):
            self.w.svc.authenticate("musa@example.com", "wrong-password")
        with self.assertRaises(Unauthorized):
            self.w.svc.authenticate("nobody@example.com", "password123")
        with self.assertRaises(Conflict):
            self.w.svc.register("MUSA@example.com", "other", "X", "password123")

    def test_registration_validation(self):
        for args in (("bad", "abc", "A", "password123"), ("a@b.co", "x", "A", "password123"),
                     ("a@b.co", "abc", " ", "password123"), ("a@b.co", "abc", "A", "short")):
            with self.assertRaises(ValidationFailed):
                self.w.svc.register(*args)

    def test_interest_count_bounds_and_validity(self):                  # FR-01
        with self.assertRaises(ValidationFailed):
            self.w.svc.set_interests(self.u, self.topics[:2])
        with self.assertRaises(ValidationFailed):
            self.w.svc.set_interests(self.u, [*self.topics[:2], 999])
        with self.assertRaises(ValidationFailed):
            self.w.svc.set_interests(self.u, [1, 1, 2])
        self.w.svc.set_interests(self.u, self.topics[:3])
        got = self.w.svc.get_explicit_interests(self.u)
        self.assertEqual({i.topic_id for i in got}, set(self.topics[:3]))
        self.assertTrue(all(i.affinity == 0.6 for i in got))
        self.assertTrue(self.w.s.users[self.u]["onboarded"])

    def test_removing_explicit_interest_preserves_affinity_and_allows_zero_FR01(self):
        self.w.svc.set_interests(self.u, self.topics[:3])
        self.w.svc.set_interests(self.u, self.topics[1:4])
        self.assertEqual(self.w.s.interests[(self.u, self.topics[0])].affinity, 0.6)
        self.assertFalse(self.w.s.interests[(self.u, self.topics[0])].is_explicit)
        # Subsequent edit may clear down to 0 explicit topics
        self.w.svc.set_interests(self.u, [])
        self.assertEqual(self.w.svc.get_explicit_interests(self.u), [])

    def test_follow_rules(self):                                          # FR-03
        with self.assertRaises(ValidationFailed):
            self.w.svc.follow(self.u, self.u)
        with self.assertRaises(ValidationFailed):
            self.w.svc.follow(self.u, 4242)
        self.w.svc.follow(self.u, self.v)
        self.w.svc.follow(self.u, self.v)                                   # idempotent
        self.assertEqual(self.w.follows.get_followee_ids(self.u), frozenset({self.v}))
        self.w.svc.unfollow(self.u, self.v)
        self.w.svc.unfollow(self.u, self.v)
        self.assertEqual(self.w.follows.get_followee_ids(self.u), frozenset())

    def test_post_tag_limit(self):                                         # FR-08
        with self.assertRaises(ValidationFailed):
            self.w.svc.create_post(self.u, HubCategory.PROJECTS, "T", "B", [1, 2, 3, 4, 5, 6])
        extra = self.w.s.add_topic("More")
        ok = self.w.svc.create_post(self.u, HubCategory.PROJECTS, "T", "B", self.topics[:5], {"repo": "x"})
        self.assertGreater(ok.id, 0)
        with self.assertRaises(ValidationFailed):
            self.w.svc.create_post(self.u, HubCategory.PROJECTS, "", "B", [])

    def test_password_hash_is_salted_and_verifiable(self):
        h = PasswordHasher(n=2**10)
        a, b = h.hash("pw-secret-1"), h.hash("pw-secret-1")
        self.assertNotEqual(a, b)
        self.assertTrue(h.verify("pw-secret-1", a))
        self.assertFalse(h.verify("pw-secret-2", a))
        self.assertFalse(h.verify("x", "garbage"))


if __name__ == "__main__":
    unittest.main()
