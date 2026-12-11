"""FeedPipeline: coordinates stages 1-3. Stage 4 (telemetry) is handled by
FeedService + EventBus so the ranking engine stays free of I/O side effects."""
from __future__ import annotations

import time
import uuid

from ..model.values import FeedRequest, FeedResult, FeedState, StageTimings
from .filters import FeedFilter
from .retriever import CandidateRetriever
from .scorer import RelevanceScorer


class FeedPipeline:
    def __init__(
        self, retriever: CandidateRetriever, scorer: RelevanceScorer, filters: list[FeedFilter]
    ) -> None:
        self._retriever = retriever
        self._scorer = scorer
        self._filters = list(filters)

    def execute(self, request: FeedRequest) -> FeedResult:
        t0 = time.perf_counter()
        candidates = self._retriever.retrieve(request)
        t1 = time.perf_counter()
        scored = self._scorer.score_all(candidates, request)
        t2 = time.perf_counter()
        state = self._run_filters(FeedState(request=request, posts=tuple(scored)))
        t3 = time.perf_counter()
        return FeedResult(
            items=state.posts,
            mode=state.mode,
            recycled=state.recycled,
            timings=StageTimings((t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000),
            candidate_count=len(candidates),
            total_ranked=len(state.posts),
            snapshot_id=uuid.uuid4().hex[:12],
        )

    def _run_filters(self, state: FeedState) -> FeedState:
        for f in self._filters:
            state = f.apply(state)
        return state
