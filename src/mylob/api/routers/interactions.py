from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import current_user_id, get_container
from ..schemas import InteractionIn

router = APIRouter(prefix="/api/v1/interactions", tags=["interactions"])


@router.post("", status_code=202)
def record_interaction(body: InteractionIn, user_id: int = Depends(current_user_id),
                       c: Container = Depends(get_container)):
    """FR-25: validated, then queued on the event bus; persistence happens asynchronously."""
    c.feed_service.record_interaction(user_id, body.post_id, body.type, body.remove)
    return {"status": "accepted"}
