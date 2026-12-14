"""Stateless JWT (Bearer) tokens. Imports only PyJWT, so it is testable without FastAPI."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt

from mylob.application.errors import Unauthorized


@dataclass(frozen=True, slots=True)
class TokenClaims:
    user_id: int
    role: str = "member"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


class JwtTokenService:
    def __init__(self, secret: str, ttl_minutes: int = 60, algorithm: str = "HS256") -> None:
        if len(secret) < 32:
            raise ValueError("JWT secret must be at least 32 characters")
        self._secret, self._ttl, self._alg = secret, ttl_minutes, algorithm

    def create_token(self, user_id: int, now: datetime | None = None, *, role: str = "member") -> str:
        issued = now or datetime.now(timezone.utc)
        payload = {
            "sub": str(user_id),
            "role": role,
            "iat": issued,
            "exp": issued + timedelta(minutes=self._ttl),
        }
        return jwt.encode(payload, self._secret, algorithm=self._alg)

    def verify_claims(self, token: str) -> TokenClaims:
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._alg],
                                 options={"require": ["exp", "sub"]})
            user_id = int(payload["sub"])
            role = payload.get("role")
            if not isinstance(role, str):
                roles = payload.get("roles")
                role = "admin" if isinstance(roles, list) and "admin" in roles else "member"
            return TokenClaims(user_id=user_id, role=role)
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise Unauthorized("Invalid or expired token") from exc

    def verify(self, token: str) -> int:
        return self.verify_claims(token).user_id
