from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import current_user_id, get_container
from ..schemas import InterestOut, InterestsIn

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get(
    "/me/interests",
    response_model=list[InterestOut],
    summary="Get current user's interests",
    description=(
        "Retrieve the explicitly selected topic interests of the "
        "currently authenticated user, including topic IDs and affinity values."
    ),
    responses={
        401: {"description": "User is not authenticated or token is invalid"},
    },
)
def get_interests(user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    return [InterestOut(topic_id=i.topic_id, affinity=i.affinity)
            for i in c.user_service.get_explicit_interests(user_id)]


@router.put(
    "/me/interests",
    status_code=200,
    response_model=list[InterestOut],
    summary="Update current user's interests",
    description=(
        "Set the topic interests for the currently authenticated user "
        "using the supplied topic IDs. Returns the updated interests."
    ),
    responses={
        401: {"description": "User is not authenticated or token is invalid"},
        422: {"description": "Invalid or missing interest data"},
    },
)
def put_interests(body: InterestsIn, user_id: int = Depends(current_user_id),
                  c: Container = Depends(get_container)):         # FR-01 / FR-02
    c.user_service.set_interests(user_id, body.topic_ids)
    return get_interests(user_id, c)


@router.post(
    "/{followee_id}/follow",
    status_code=200,
    summary="Follow a user",
    description=(
        "Follow another user identified by their user ID. "
        "This operation is idempotent."
    ),
    responses={
        401: {"description": "User is not authenticated or token is invalid"},
        422: {"description": "Invalid followee ID or request data"},
    },
)
def follow(followee_id: int, user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    c.user_service.follow(user_id, followee_id)                    # FR-05 (idempotent)
    return {"following": True}


@router.delete(
    "/{followee_id}/follow",
    status_code=200,
    summary="Unfollow a user",
    description=(
        "Stop following another user identified by their user ID."
    ),
    responses={
        401: {"description": "User is not authenticated or token is invalid"},
        422: {"description": "Invalid followee ID or request data"},
    },
)
def unfollow(followee_id: int, user_id: int = Depends(current_user_id), c: Container = Depends(get_container)):
    c.user_service.unfollow(user_id, followee_id)
    return {"following": False}
