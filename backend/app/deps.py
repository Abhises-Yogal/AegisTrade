import ipaddress
import uuid

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import User, UserSession
from .security import decode_access_token, utcnow

bearer_scheme = HTTPBearer(auto_error=False)

UNKNOWN_IP = "0.0.0.0"  # noqa: S104  (a placeholder value, not a bind address)


def client_ip(request: Request) -> str:
    """Peer address, validated and normalised so it is safe to store in an INET column.
    TODO (Week 7): behind Nginx, trust X-Forwarded-For only from known proxy addresses."""
    host = request.client.host if request.client else ""
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        return UNKNOWN_IP


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the bearer token to an active user, or answer 401 (always the same message)."""
    unauthorized = HTTPException(
        status_code=401,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        claims = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(claims["sub"])
        family_id = uuid.UUID(claims["sid"])
    except (jwt.PyJWTError, ValueError):
        raise unauthorized from None

    user = db.get(User, user_id)
    if user is None or user.status != "active":
        raise unauthorized  # disabled accounts lose access immediately, not at token expiry

    # The login session must still be alive: logout and theft detection revoke it, which
    # invalidates access tokens at once instead of waiting up to 15 minutes.
    # (Week 7 moves this check to a Redis deny-list to save the database round trip.)
    live_session = db.scalar(
        select(UserSession.id)
        .where(
            UserSession.family_id == family_id,
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > utcnow(),
        )
        .limit(1)
    )
    if live_session is None:
        raise unauthorized
    return user


def require_role(role: str):
    """Dependency factory: `Depends(require_role("admin"))`. Checks the role stored in the
    database, so a demoted admin loses access at once even with a valid token."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role != role:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user

    return checker
