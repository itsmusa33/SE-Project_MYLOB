import logging
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from mylob.domain.model.enums import HubCategory
from ..container import Container
from ..deps import current_claims, get_container
from ..schemas import AuthorOut, FeedItemOut, FeedOut, ScoreBreakdownOut
from ..security import TokenClaims

router = APIRouter(prefix="/api/v1", tags=["feed"])
logger = logging.getLogger(__name__)


@router.get(
    "/feed",
    response_model=FeedOut,
    summary="Get personalized feed",
    description=(
        "Retrieve a personalized feed for the authenticated user. "
        "Supports pagination using a cursor, filtering by hub category, "
        "and optional debug scoring information for administrators."
    ),
    responses={
        401: {"description": "User is not authenticated or token is invalid"},
        403: {"description": "Admin role is required to access debug information"},
        422: {"description": "Invalid query parameters"},
    },
)
def get_feed(
    request: Request,
    limit: int = Query(20, ge=1, le=50),                 # FR-15: >50 -> 422
    cursor: Optional[str] = None,
    hub: Optional[HubCategory] = None,                   # FR-05
    debug: bool = False,                                 # FR-17 / FR-23
    claims: TokenClaims = Depends(current_claims),       # UR-08: caller's own feed
    c: Container = Depends(get_container),
):
    if debug and not claims.is_admin:
        raise HTTPException(status_code=403, detail="Admin role required for debug output")
    user_id = claims.user_id
    t0 = time.perf_counter()
    page = c.feed_service.get_feed(user_id, limit, cursor, hub)
    items = []
    for sp in page.items:
        p = sp.candidate
        items.append(FeedItemOut(
            post_id=p.post_id, title=p.title, hub_category=p.hub_category, tag_ids=sorted(p.tag_ids),
            author=AuthorOut(id=p.author_id, username=p.author_username), created_at=p.created_at,
            like_count=p.like_count, comment_count=p.comment_count, bookmark_count=p.bookmark_count,
            metadata=dict(p.metadata) if p.metadata else None,
            score=sp.score if debug else None,
            breakdown=ScoreBreakdownOut(**vars_of(sp.breakdown)) if debug else None,
            sources=sorted(s.value for s in p.sources) if debug else None,
        ))
    logger.info("feed_request request_id=%s user=%s mode=%s returned=%d total_ms=%.1f",
                getattr(request.state, "request_id", "-"), user_id, page.mode.value, len(items),
                (time.perf_counter() - t0) * 1000)
    return FeedOut(items=items, next_cursor=page.next_cursor, mode=page.mode,
                   recycled=page.recycled, cursor_expired=page.cursor_expired)


def vars_of(b):
    return {"interest": b.interest, "recency": b.recency, "engagement": b.engagement,
            "follow_affinity": b.follow_affinity, "total": b.total}
