from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import current_user_id, get_container
from ..schemas import InteractionIn

router = APIRouter(prefix="/api/v1/interactions", tags=["interactions"])


@router.post("", status_code=202)
def record_interaction(body: InteractionIn, user_id: int = Depends(current_user_id),
                       c: Container = Depends(get_container)):
    """FR-18: validated, then queued on the event bus; persistence happens asynchronously."""
    c.feed_service.record_interaction(user_id, body.post_id, body.type, body.remove)
    return {"status": "accepted"}


@router.delete("", status_code=202)
def remove_interaction(body: InteractionIn, user_id: int = Depends(current_user_id),
                       c: Container = Depends(get_container)):
    """FR-18: remove an existing LIKE or BOOKMARK; DELETE on other types returns 422."""
    c.feed_service.record_interaction(user_id, body.post_id, body.type, is_removal=True)
    return {"status": "accepted"}
