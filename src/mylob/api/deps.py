from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mylob.application.errors import Unauthorized
from .container import Container

_bearer = HTTPBearer(auto_error=False)   # we raise 401 ourselves (FR-24)


def get_container(request: Request) -> Container:
    return request.app.state.container


def current_user_id(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    container: Container = Depends(get_container),
) -> int:
    if creds is None or creds.scheme.lower() != "bearer":
        raise Unauthorized("Missing bearer token")
    return container.tokens.verify(creds.credentials)
