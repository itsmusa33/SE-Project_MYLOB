import math
import unittest
from datetime import datetime, timedelta, timezone

from mylob.domain.model.affinity import AffinityPolicy, AffinityProfile, UserInterest
from mylob.domain.model.enums import CandidateSource, FeedMode, HubCategory, InteractionType
from mylob.domain.model.values import (
    CandidateLimits, FeedRequest, FeedState, PostCandidate, ScoredPost, ScoreBreakdown,
    ScoringContext, ScoringWeights, UserProfile,
)
from mylob.domain.ranking.filters import (
    AuthorDiversityFilter, CategoryDiversityFilter, ColdStartFallbackFilter, SeenPostFilter,
)
from mylob.domain.ranking.retriever import CandidateRetriever
from mylob.domain.ranking.scorer import RelevanceScorer
from mylob.domain.ranking.strategies import RecencyOnlyStrategy, WeightedLinearStrategy
from tests.support.in_memory import NOW, build_world


def cand(pid, author=1, hub=HubCategory.PROJECTS, tags=(), age_h=1.0, likes=0, comments=0, bookmarks=0):
    return PostCandidate(pid, author, f"u{author}", hub, f"t{pid}", NOW - timedelta(hours=age_h),
                         frozenset(tags), likes, comments, bookmarks)


def profile(uid=99, aff=None, follows=(), history=False):
    return UserProfile(uid, AffinityProfile(aff or {}), frozenset(follows), history)


def request(prof=None, limit=20, hub=None):
    return FeedRequest(99, limit, hub, NOW, prof or profile())


class WeightsAndAffinity(unittest.TestCase):
    def test_default_weights_sum_to_one(self):
        w = ScoringWeights()
        self.assertAlmostEqual(w.w_interest + w.w_recency + w.w_engagement + w.w_follow, 1.0)

    def test_invalid_weights_fail_fast(self):                       # FR-15
        with self.assertRaises(ValueError):
            ScoringWeights(0.5, 0.5, 0.5, 0.5)
        with self.assertRaises(ValueError):
            ScoringWeights(-0.1, 0.5, 0.4, 0.2)

    def test_like_adds_005(self):                                   # FR-28 worked example
        p = AffinityPolicy()
        self.assertEqual(p.clamp(0.55 + p.delta_for(InteractionType.LIKE)), 0.60)

    def test_deltas_and_impression(self):
        p = AffinityPolicy()
        self.assertEqual([p.delta_for(t) for t in (InteractionType.CLICK, InteractionType.COMMENT,
                                                   InteractionType.BOOKMARK)], [0.02, 0.08, 0.10])
        self.assertEqual(p.delta_for(InteractionType.IMPRESSION), 0.0)

    def test_clamped_to_unit_interval(self):                        # FR-04 / E13
        p = AffinityPolicy()
        self.assertEqual(p.clamp(0.98 + 0.10), 1.0)
        self.assertEqual(p.clamp(-0.2), 0.0)

    def test_decay_is_lazy_and_explicit_floor_holds(self):          # FR-20
        p = AffinityPolicy()
        learned = UserInterest(1, 1, 0.8, False, NOW - timedelta(days=10))
        explicit = UserInterest(1, 2, 0.6, True, NOW - timedelta(days=1000))
        self.assertAlmostEqual(p.current(learned, NOW), round(0.8 * 0.99 ** 10, 3), places=3)
        self.assertEqual(p.current(explicit, NOW), 0.3)
        self.assertLess(p.current(UserInterest(1, 3, 0.6, False, NOW - timedelta(days=1000)), NOW), 0.01)

    def test_integer_full_days_decay_FR20(self):
        p = AffinityPolicy()
        # 10 days + 23 hours still uses N = 10 full days per FR-20
        interest = UserInterest(1, 1, 0.60, True, NOW - timedelta(days=10, hours=23))
        self.assertAlmostEqual(p.current(interest, NOW), 0.543, delta=0.001)
        expired_explicit = UserInterest(1, 2, 0.60, True, NOW - timedelta(days=100))
        self.assertEqual(p.current(expired_explicit, NOW), 0.3)

    def test_integer_day_decay_boundaries_and_floors_FR20(self):
        p = AffinityPolicy()
        # 23h59m -> N = 0 full days (unchanged); 24h00m -> N = 1 full day
        self.assertEqual(
            p.current(UserInterest(1, 1, 0.60, True, NOW - timedelta(hours=23, minutes=59)), NOW),
            0.60,
        )
        self.assertEqual(
            p.current(UserInterest(1, 1, 0.60, True, NOW - timedelta(hours=24)), NOW),
            round(0.60 * 0.99, 3),
        )
        # 47h59m -> N = 1 full day; 48h00m -> N = 2 full days
        self.assertEqual(
            p.current(UserInterest(1, 1, 0.60, True, NOW - timedelta(hours=47, minutes=59)), NOW),
            round(0.60 * 0.99, 3),
        )
        self.assertEqual(
            p.current(UserInterest(1, 1, 0.60, True, NOW - timedelta(hours=48)), NOW),
            round(0.60 * 0.99 ** 2, 3),
        )
        # Explicit tag floors at 0.3; explicit tag already below 0.3 is not boosted
        self.assertEqual(
            p.current(UserInterest(1, 2, 0.60, True, NOW - timedelta(days=500)), NOW),
            0.3,
        )
        self.assertEqual(
            p.current(UserInterest(1, 3, 0.20, True, NOW - timedelta(days=500)), NOW),
            0.2,
        )
        # Implicit tag decays to 0.0 (at 3-decimal precision)
        self.assertEqual(
            p.current(UserInterest(1, 4, 0.60, False, NOW - timedelta(days=1000)), NOW),
            0.0,
        )


class Strategies(unittest.TestCase):
    def ctx(self, prof=None, e_max=10):
        return ScoringContext(prof or profile(), NOW, e_max)

    def test_recency_half_life_48h(self):
        s = WeightedLinearStrategy()
        self.assertAlmostEqual(s.score(cand(1, age_h=48), self.ctx()).recency, 0.5)
        self.assertAlmostEqual(s.score(cand(1, age_h=0), self.ctx()).recency, 1.0)

    def test_weighted_total_matches_formula(self):
        prof = profile(aff={1: 0.8, 2: 0.4}, follows=[7])
        c = cand(1, author=7, tags=[1, 2], age_h=48, likes=3)
        b = WeightedLinearStrategy().score(c, self.ctx(prof, e_max=3))
        self.assertAlmostEqual(b.interest, 0.6)        # mean of 0.8 and 0.4
        self.assertAlmostEqual(b.engagement, 1.0)      # raw == E_max
        self.assertEqual(b.follow_affinity, 1.0)
        self.assertAlmostEqual(b.total, 0.4 * 0.6 + 0.25 * 0.5 + 0.2 * 1.0 + 0.15 * 1.0)

    def test_untagged_post_has_zero_interest(self):                 # E5
        self.assertEqual(WeightedLinearStrategy().score(cand(1), self.ctx(profile(aff={1: 1.0}))).interest, 0.0)

    def test_zero_max_engagement_no_division_error(self):           # E11
        self.assertEqual(WeightedLinearStrategy().score(cand(1), self.ctx(e_max=0)).engagement, 0.0)

    def test_engagement_is_log_damped(self):
        s = WeightedLinearStrategy()
        low = s.score(cand(1, likes=10), self.ctx(e_max=1000)).engagement
        self.assertAlmostEqual(low, math.log1p(10) / math.log1p(1000))
        self.assertGreater(low, 10 / 1000)  # log damping lifts small posts vs linear

    def test_recency_only_strategy(self):
        b = RecencyOnlyStrategy().score(cand(1, age_h=48), self.ctx())
        self.assertAlmostEqual(b.total, 0.5)

    def test_zero_follower_author_not_penalised(self):              # E4
        self.assertEqual(WeightedLinearStrategy().score(cand(1, author=5), self.ctx()).follow_affinity, 0.0)


class Scorer(unittest.TestCase):
    def test_ties_broken_by_created_at_then_post_id(self):          # FR-16 / E6
        cands = [cand(1, age_h=5), cand(2, age_h=5), cand(3, age_h=2)]
        # recency-only with a huge half-life makes near-equal; use identical age for 1,2
        scorer = RelevanceScorer(RecencyOnlyStrategy(half_life_hours=1e12))
        ids = [s.candidate.post_id for s in scorer.score_all(cands, request())]
        self.assertEqual(ids[0], 3)            # newer wins any tie
        self.assertEqual(ids[1:], [2, 1])      # same time -> higher post_id first

    def test_deterministic(self):
        cands = [cand(i, age_h=i % 7, likes=i % 5) for i in range(1, 60)]
        scorer = RelevanceScorer(WeightedLinearStrategy())
        a = [s.candidate.post_id for s in scorer.score_all(cands, request())]
        b = [s.candidate.post_id for s in scorer.score_all(list(reversed(cands)), request())]
        self.assertEqual(a, b)


class Retriever(unittest.TestCase):
    def setUp(self):
        self.s, self.posts, _, _, _, self.trend, _ = build_world()
        self.me = self.s.add_user()
        self.alice = self.s.add_user()
        self.bob = self.s.add_user()
        self.t1 = self.s.add_topic("AI")

    def run_retriever(self, prof, limits=None, hub=None):
        return CandidateRetriever(self.posts, self.trend, limits).retrieve(
            FeedRequest(self.me, 20, hub, NOW, prof))

    def test_three_sources_deduped_with_source_labels(self):        # FR-10 / FR-11
        followed_and_tagged = self.s.add_post(self.alice, tags=[self.t1])
        trending_only = self.s.add_post(self.bob, likes=9)
        self.s.trending = [followed_and_tagged, trending_only]
        out = self.run_retriever(profile(self.me, {self.t1: 0.6}, [self.alice]))
        by_id = {c.post_id: c for c in out}
        self.assertEqual(len(out), 2)                                # no duplicates
        self.assertEqual(by_id[followed_and_tagged].sources,
                         {CandidateSource.FOLLOWED, CandidateSource.INTEREST, CandidateSource.TRENDING})
        self.assertEqual(by_id[trending_only].sources, {CandidateSource.TRENDING})

    def test_excludes_own_deleted_and_old_posts(self):              # FR-13 / E12
        self.s.add_post(self.me)                                       # own
        gone = self.s.add_post(self.alice)
        self.s.posts[gone].deleted = True
        self.s.add_post(self.alice, age_hours=24 * 15)                 # outside 14-day window
        inactive = self.s.add_user(deleted=True)
        self.s.add_post(inactive)
        ok = self.s.add_post(self.alice)
        out = self.run_retriever(profile(self.me, follows=[self.alice, inactive]))
        self.assertEqual([c.post_id for c in out], [ok])

    def test_total_cap_500_priority_order_FR06(self):                   # FR-06
        for _ in range(300):
            self.s.add_post(self.alice)
        for _ in range(300):
            self.s.add_post(self.bob, tags=[self.t1])
        for _ in range(100):
            self.s.trending.append(self.s.add_post(self.bob, likes=1))
        out = self.run_retriever(profile(self.me, {self.t1: 0.6}, [self.alice]))
        self.assertEqual(len(out), 500)
        self.assertEqual(sum(1 for c in out if CandidateSource.FOLLOWED in c.sources), 300)
        self.assertEqual(sum(1 for c in out if CandidateSource.INTEREST in c.sources), 200)

        # When followed + interest < 500, trending fills remaining slots
        out_with_trending = CandidateRetriever(
            self.posts, self.trend, CandidateLimits(followed_limit=100, interest_limit=100, total_cap=250)
        ).retrieve(FeedRequest(self.me, 20, None, NOW, profile(self.me, {self.t1: 0.6}, [self.alice])))
        self.assertEqual(len(out_with_trending), 250)
        self.assertTrue(any(CandidateSource.TRENDING in c.sources for c in out_with_trending))

    def test_trending_failure_degrades_gracefully_NFR04(self):
        class BrokenTrending:
            def top(self, limit, hub_filter):
                raise RuntimeError("trending unavailable")
        ok = self.s.add_post(self.alice)
        out = CandidateRetriever(self.posts, BrokenTrending()).retrieve(
            FeedRequest(self.me, 20, None, NOW, profile(self.me, follows=[self.alice]))
        )
        self.assertEqual([c.post_id for c in out], [ok])

    def test_hub_filter(self):                                        # FR-09
        self.s.add_post(self.alice, hub=HubCategory.COURSES)
        p = self.s.add_post(self.alice, hub=HubCategory.PROJECTS)
        out = self.run_retriever(profile(self.me, follows=[self.alice]), hub=HubCategory.PROJECTS)
        self.assertEqual([c.post_id for c in out], [p])


def state(posts, prof=None, limit=20):
    return FeedState(request(prof, limit), tuple(ScoredPost(c, ScoreBreakdown.zero()) for c in posts))


class Filters(unittest.TestCase):
    def setUp(self):
        self.s, self.posts, _, _, self.seen, self.trend, _ = build_world()

    def test_seen_filter_drops_seen(self):                           # FR-17
        a, b = cand(1), cand(2)
        self.seen.mark_seen(99, 1, NOW - timedelta(days=1))
        out = SeenPostFilter(self.seen).apply(state([a, b]))
        self.assertEqual([p.candidate.post_id for p in out.posts], [2])
        self.assertFalse(out.recycled)

    def test_seen_window_expires_after_7_days(self):
        self.seen.mark_seen(99, 1, NOW - timedelta(days=8))
        out = SeenPostFilter(self.seen).apply(state([cand(1)]))
        self.assertEqual(len(out.posts), 1)

    def test_all_seen_recycles_instead_of_empty(self):                # E7
        self.seen.mark_seen(99, 1, NOW)
        out = SeenPostFilter(self.seen).apply(state([cand(1)]))
        self.assertEqual(len(out.posts), 1)
        self.assertTrue(out.recycled)

    def test_author_cap_3_per_20_defers_not_drops(self):             # FR-19
        posts = [cand(i, author=1) for i in range(1, 11)] + [cand(100 + i, author=2 + i) for i in range(30)]
        out = AuthorDiversityFilter(3).apply(state(posts))
        self.assertEqual(len(out.posts), len(posts))                  # nothing dropped
        first_page = [p.candidate.author_id for p in out.posts[:20]]
        self.assertLessEqual(first_page.count(1), 3)

    def test_author_cap_relaxes_when_only_one_author_left(self):
        out = AuthorDiversityFilter(3).apply(state([cand(i, author=1) for i in range(1, 8)]))
        self.assertEqual(len(out.posts), 7)

    def test_author_cap_per_20_post_block_FR13(self):                  # FR-13
        posts = [cand(i, author=1) for i in range(1, 15)] + [cand(100 + i, author=2 + i) for i in range(50)]
        out = AuthorDiversityFilter(3).apply(state(posts, limit=50))
        authors = [p.candidate.author_id for p in out.posts[:50]]
        self.assertLessEqual(authors[:20].count(1), 3)
        self.assertLessEqual(authors[20:40].count(1), 3)
        self.assertLessEqual(authors[40:50].count(1), 3)
        self.assertLessEqual(authors.count(1), 9)

    def test_author_block_caps_across_limit_boundaries_FR13(self):
        posts = [cand(i, author=1) for i in range(1, 16)] + [cand(100 + i, author=2 + i) for i in range(60)]
        for limit in (1, 20, 21, 40, 50):
            with self.subTest(limit=limit):
                out = AuthorDiversityFilter(3).apply(state(posts, limit=limit))
                authors = [p.candidate.author_id for p in out.posts]
                self.assertEqual(len(authors), len(posts))
                self.assertEqual(authors.count(1), 15)
                expected_page_cap = math.ceil(limit / 20) * 3
                self.assertLessEqual(authors[:limit].count(1), min(limit, expected_page_cap))
                for start in (0, 20, 40):
                    self.assertLessEqual(authors[start:start + 20].count(1), 3)
                # Surplus posts from author=1 are deferred to later blocks, not dropped
                self.assertGreater(authors[20:].count(1), 0)

    def test_seen_failure_degrades_gracefully_NFR04(self):
        class BrokenSeen:
            def filter_seen(self, user_id, post_ids, since):
                raise RuntimeError("seen storage down")
        out = SeenPostFilter(BrokenSeen()).apply(state([cand(1), cand(2)]))
        self.assertEqual([p.candidate.post_id for p in out.posts], [1, 2])

    def test_cold_start_ignores_posts_older_than_14_days_FR14(self):
        u = self.s.add_user()
        self.s.add_post(u, hub=HubCategory.PROJECTS, age_hours=24 * 20)
        fresh = self.s.add_post(u, hub=HubCategory.PROJECTS, age_hours=1)
        me = self.s.add_user()
        out = ColdStartFallbackFilter(self.posts, self.trend, per_hub=2).apply(
            FeedState(FeedRequest(me, 20, None, NOW, profile(me)), ())
        )
        self.assertEqual([p.candidate.post_id for p in out.posts], [fresh])

    def test_empty_personalized_hub_keeps_personalized_mode_FR12(self):
        me = self.s.add_user()
        prof = profile(me, aff={1: 0.6})
        out = ColdStartFallbackFilter(self.posts, self.trend).apply(
            FeedState(FeedRequest(me, 20, HubCategory.EVENTS_WORKSHOPS, NOW, prof), ())
        )
        self.assertEqual(out.mode, FeedMode.PERSONALIZED)
        self.assertEqual(out.posts, ())

    def test_category_never_three_in_a_row_when_avoidable(self):      # FR-18
        posts = [cand(i, author=i, hub=HubCategory.PROJECTS) for i in range(1, 9)] + \
                [cand(20 + i, author=20 + i, hub=HubCategory.COURSES) for i in range(4)]
        out = CategoryDiversityFilter(2).apply(state(posts))
        hubs = [p.candidate.hub_category for p in out.posts]
        self.assertEqual(len(hubs), 12)
        for i in range(len(hubs) - 2):
            if i < 8:  # while other hubs remain
                self.assertFalse(hubs[i] == hubs[i + 1] == hubs[i + 2], hubs)

    def test_category_relaxes_when_single_hub(self):                  # E9
        out = CategoryDiversityFilter(2).apply(state([cand(i, author=i) for i in range(1, 6)]))
        self.assertEqual(len(out.posts), 5)

    def test_cold_start_blends_hubs_round_robin(self):                # FR-20 / E1
        u = self.s.add_user()
        for hub in HubCategory:
            for _ in range(3):
                self.s.add_post(u, hub=hub)
        me = self.s.add_user()
        f = ColdStartFallbackFilter(self.posts, self.trend, per_hub=2)
        st = FeedState(FeedRequest(me, 20, None, NOW, profile(me)), ())
        out = f.apply(st)
        self.assertEqual(out.mode, FeedMode.COLD_START)
        self.assertEqual(len(out.posts), 16)
        first_eight = {p.candidate.hub_category for p in out.posts[:8]}
        self.assertEqual(len(first_eight), 8)                          # every hub appears up front

    def test_cold_start_is_noop_for_personalised_user(self):
        me = self.s.add_user()
        prof = profile(me, follows=[5])
        posts = (ScoredPost(cand(1), ScoreBreakdown.zero()),)
        out = ColdStartFallbackFilter(self.posts, self.trend).apply(
            FeedState(FeedRequest(me, 20, None, NOW, prof), posts))
        self.assertEqual(out.mode, FeedMode.PERSONALIZED)
        self.assertEqual(out.posts, posts)

    def test_empty_personalised_feed_falls_back(self):                # never-empty rule
        u = self.s.add_user()
        self.s.add_post(u)
        me = self.s.add_user()
        out = ColdStartFallbackFilter(self.posts, self.trend).apply(
            FeedState(FeedRequest(me, 20, None, NOW, profile(me, follows=[u + 50])), ()))
        self.assertEqual(len(out.posts), 1)


if __name__ == "__main__":
    unittest.main()
