"""JWT RBAC security helper for FastAPI endpoints (Viewer, Engineer, Auditor, Admin)."""

from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, Iterable, Set

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

JWT_ALGORITHM = "HS256"
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)
bearer_scheme = HTTPBearer(auto_error=False)


class Role(str, Enum):
    VIEWER = "Viewer"
    ENGINEER = "Engineer"
    AUDITOR = "Auditor"
    ADMIN = "Admin"


ROLE_CLASSIFICATION_ACCESS: Dict[Role, Set[str]] = {
    Role.VIEWER: {"PUBLIC"},
    Role.ENGINEER: {"PUBLIC", "PARTNER", "INTERNAL"},
    Role.AUDITOR: {"PUBLIC", "PARTNER", "INTERNAL", "CLASSIFIED"},
    Role.ADMIN: {"PUBLIC", "PARTNER", "INTERNAL", "CLASSIFIED"},
}


def get_jwt_secret() -> str:
    env_secret = os.environ.get("JWT_SECRET_KEY", "").strip()
    if env_secret and "<replace-" not in env_secret:
        return env_secret
    return _EPHEMERAL_DEV_SECRET


def issue_token(subject: str, role: Role, expires_minutes: int = 60) -> str:
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role.value,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    try:
        return jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired JWT token: {exc}",
        ) from exc


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer JWT token.",
        )
    claims = decode_token(credentials.credentials)
    role_val = claims.get("role")
    try:
        role = Role(role_val)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Unknown role in JWT: {role_val}",
        ) from exc
    return {
        "sub": claims.get("sub", "anonymous"),
        "role": role,
        "allowed_classifications": ROLE_CLASSIFICATION_ACCESS[role],
    }


def require_roles(*allowed_roles: Role):
    allowed_set: Set[Role] = set(allowed_roles)

    def _dependency(principal: Dict[str, Any] = Depends(get_current_principal)) -> Dict[str, Any]:
        if principal["role"] not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{principal['role'].value}' lacks permission; required: {sorted(r.value for r in allowed_set)}",
            )
        return principal

    return _dependency