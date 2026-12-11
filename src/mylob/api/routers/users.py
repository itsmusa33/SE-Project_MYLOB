from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import current_user_id, get_container
from ..schemas import InterestOut, InterestsIn

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get("/me/interests", response_model=list[InterestOut])
def get_interests(user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    return [InterestOut(topic_id=i.topic_id, affinity=i.affinity)
            for i in c.user_service.get_explicit_interests(user_id)]


@router.put("/me/interests", status_code=200, response_model=list[InterestOut])
def put_interests(body: InterestsIn, user_id: int = Depends(current_user_id),
                  c: Container = Depends(get_container)):         # FR-01 / FR-02
    c.user_service.set_interests(user_id, body.topic_ids)
    return get_interests(user_id, c)


@router.post("/{followee_id}/follow", status_code=200)
def follow(followee_id: int, user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    c.user_service.follow(user_id, followee_id)                    # FR-05 (idempotent)
    return {"following": True}


@router.delete("/{followee_id}/follow", status_code=200)
def unfollow(followee_id: int, user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    c.user_service.unfollow(user_id, followee_id)
    return {"following": False}
