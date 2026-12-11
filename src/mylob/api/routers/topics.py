from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import get_container
from ..schemas import TopicOut

router = APIRouter(prefix="/api/v1", tags=["topics"])


@router.get("/topics", response_model=list[TopicOut])
def list_topics(c: Container = Depends(get_container)):          # FR-03 (public)
    return [TopicOut(id=t.id, slug=t.slug, name=t.name) for t in c.user_service.list_topics()]
