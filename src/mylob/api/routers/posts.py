from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import current_user_id, get_container
from ..schemas import PostCreatedOut, PostIn

router = APIRouter(prefix="/api/v1/posts", tags=["posts"])


@router.post("", response_model=PostCreatedOut, status_code=201)
def create_post(body: PostIn, user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    created = c.user_service.create_post(
        user_id, body.hub_category, body.title, body.body, body.topic_ids, body.metadata)
    return PostCreatedOut(id=created.id, created_at=created.created_at)
