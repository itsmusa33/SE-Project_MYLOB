from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import get_container
from ..schemas import TopicOut

router = APIRouter(prefix="/api/v1", tags=["topics"])


@router.get(
    "/topics",
    response_model=list[TopicOut],
    summary="List available topics",
    description=(
        "Retrieve a list of all available topics, including each topic's "
        "ID, slug, and name. This endpoint is publicly accessible and "
        "does not require authentication."
    ),
    responses={
        422: {"description": "Invalid request parameters"},
    },
)
def list_topics(c: Container = Depends(get_container)):          # FR-03 (public)
    return [TopicOut(id=t.id, slug=t.slug, name=t.name) for t in c.user_service.list_topics()]
