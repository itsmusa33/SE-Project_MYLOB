"""Stateless JWT (Bearer) tokens. Imports only PyJWT, so it is testable without FastAPI."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from mylob.application.errors import Unauthorized


class JwtTokenService:
    def __init__(self, secret: str, ttl_minutes: int = 60, algorithm: str = "HS256") -> None:
        if len(secret) < 32:
            raise ValueError("JWT secret must be at least 32 characters")
        self._secret, self._ttl, self._alg = secret, ttl_minutes, algorithm

    def create_token(self, user_id: int, now: datetime | None = None) -> str:
        issued = now or datetime.now(timezone.utc)
        payload = {"sub": str(user_id), "iat": issued, "exp": issued + timedelta(minutes=self._ttl)}
        return jwt.encode(payload, self._secret, algorithm=self._alg)

    def verify(self, token: str) -> int:
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._alg],
                                 options={"require": ["exp", "sub"]})
            return int(payload["sub"])
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise Unauthorized("Invalid or expired token") from exc
