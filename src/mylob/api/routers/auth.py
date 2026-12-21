from fastapi import APIRouter, Depends

from ..container import Container
from ..deps import get_container
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=201,
    summary="Register a new user",
    description="Create a new user account using an email, username, display name, and password.",
    responses={
        422: {"description": "Invalid or missing registration data"},
    },
)
def register(body: RegisterIn, c: Container = Depends(get_container)):
    u = c.user_service.register(body.email, body.username, body.display_name, body.password)
    return UserOut(id=u.id, email=u.email, username=u.username, display_name=u.display_name)


@router.post(
    "/login",
    response_model=TokenOut,
    summary="Log in a user",
    description="Authenticate a user using their email and password and return an access token.",
    responses={
        401: {"description": "Invalid email or password"},
        422: {"description": "Invalid or missing login data"},
    },
)
def login(body: LoginIn, c: Container = Depends(get_container)):
    user = c.user_service.authenticate(body.email, body.password)
    return TokenOut(access_token=c.tokens.create_token(user.id))