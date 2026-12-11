"""NFR-01 proxy: pipeline compute cost (stages 1-3) at the SRS candidate cap.

This measures only the in-process ranking engine against in-memory repositories.
It does NOT include database time; see README 'Performance' for the load-test plan.
"""
import random
import statistics
import time
import unittest

from mylob.application.config import FeedConfig
from mylob.application.factory import build_pipeline
from mylob.domain.model.affinity import AffinityProfile
from mylob.domain.model.enums import HubCategory
from mylob.domain.model.values import FeedRequest, UserProfile
from tests.support.in_memory import NOW, build_world


class PipelineCost(unittest.TestCase):
    def test_500_candidates_well_inside_budget(self):
        rnd = random.Random(7)
        s, posts, _, _, seen, trend, _ = build_world()
        me = s.add_user()
        authors = [s.add_user() for _ in range(80)]
        topics = [s.add_topic(f"T{i}") for i in range(12)]
        hubs = list(HubCategory)
        for _ in range(600):
            s.add_post(rnd.choice(authors), rnd.choice(hubs), rnd.sample(topics, rnd.randint(0, 4)),
                       age_hours=rnd.uniform(0, 300), likes=rnd.randint(0, 80), comments=rnd.randint(0, 20))
        s.trending = [p for p in list(s.posts)[:100]]
        profile = UserProfile(me, AffinityProfile({t: 0.6 for t in topics[:5]}),
                              frozenset(authors[:25]), True)
        pipeline = build_pipeline(FeedConfig(), posts, trend, seen)
        req = FeedRequest(me, 20, None, NOW, profile)
        pipeline.execute(req)                                   # warm-up
        samples = []
        for _ in range(30):
            t0 = time.perf_counter()
            result = pipeline.execute(req)
            samples.append((time.perf_counter() - t0) * 1000)
        self.assertLessEqual(result.candidate_count, 500)
        p95 = sorted(samples)[int(0.95 * len(samples)) - 1]
        print(f"\n[perf] candidates={result.candidate_count} ranked={result.total_ranked} "
              f"median={statistics.median(samples):.1f} ms p95={p95:.1f} ms")
        self.assertLess(p95, 150)   # generous bound; the whole request budget is 300 ms


if __name__ == "__main__":
    unittest.main()
