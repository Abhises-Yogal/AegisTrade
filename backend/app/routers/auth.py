import logging
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import client_ip, get_current_user
from ..models import User, UserSession
from ..schemas import LoginIn, RefreshIn, RegisterIn, TokenOut
from ..security import (
    DUMMY_HASH,
    as_utc,
    create_access_token,
    decrypt_pii,
    email_lookup_hash,
    encrypt_pii,
    hash_password,
    hash_token,
    needs_rehash,
    new_refresh_token,
    utcnow,
    verify_password,
)

# Security events go to a dedicated logger (shipped to ELK in Week 13).
# Never log passwords, tokens or email addresses.
log = logging.getLogger("aegis.auth")

router = APIRouter(prefix="/auth", tags=["auth"])


def _invalid_credentials() -> HTTPException:
    # One message for every failure reason, so responses reveal nothing.
    return HTTPException(status_code=401, detail="Invalid credentials")


def _invalid_refresh_token() -> HTTPException:
    return HTTPException(status_code=401, detail="Invalid refresh token")


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    now = utcnow()
    live = select(UserSession).where(
        UserSession.family_id == family_id, UserSession.revoked_at.is_(None)
    )
    for session in db.scalars(live):
        session.revoked_at = now


def _issue_tokens(db: Session, user: User, family_id: uuid.UUID, request: Request) -> TokenOut:
    """Create a refresh-token row (hash only) and sign a matching access token."""
    refresh_token = new_refresh_token()
    now = utcnow()
    db.add(
        UserSession(
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_token(refresh_token),
            ip=client_ip(request),
            user_agent=request.headers.get("user-agent", "")[:256],
            created_at=now,
            expires_at=now + timedelta(days=settings.refresh_ttl_days),
        )
    )
    return TokenOut(
        access_token=create_access_token(str(user.id), user.role, str(family_id)),
        refresh_token=refresh_token,
        expires_in=settings.access_ttl_min * 60,
    )


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    message = {"detail": "If the email is valid, the account has been created."}
    user = User(
        email_hash=email_lookup_hash(body.email),
        email_encrypted=encrypt_pii(body.email),
        password_hash=hash_password(body.password),  # hashed before the insert on every path
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        log.info("register_duplicate", extra={"event": "register_duplicate"})
        return message  # identical to the success response: no account enumeration
    log.info("user_registered", extra={"event": "user_registered", "user_id": str(user.id)})
    return message


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    user = db.scalar(select(User).where(User.email_hash == email_lookup_hash(body.email)))

    if user is None:
        verify_password(DUMMY_HASH, body.password)  # equalise timing with the real path
        log.warning("login_failed", extra={"event": "login_failed", "reason": "unknown", "ip": ip})
        raise _invalid_credentials()

    now = utcnow()
    locked = user.locked_until is not None and as_utc(user.locked_until) > now
    if user.status != "active" or locked:
        log.warning(
            "login_blocked",
            extra={"event": "login_blocked", "user_id": str(user.id), "ip": ip},
        )
        raise _invalid_credentials()  # same response: do not reveal that the account is locked

    if not verify_password(user.password_hash, body.password):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.max_failed_attempts:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            log.warning(
                "account_locked",
                extra={"event": "account_locked", "user_id": str(user.id), "ip": ip},
            )
        db.commit()
        log.warning(
            "login_failed",
            extra={"event": "login_failed", "user_id": str(user.id), "ip": ip},
        )
        raise _invalid_credentials()

    user.failed_attempts = 0
    user.locked_until = None
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)  # upgrade old hashes transparently
    tokens = _issue_tokens(db, user, uuid.uuid4(), request)  # new login = new token family
    db.commit()
    log.info("login_success", extra={"event": "login_success", "user_id": str(user.id), "ip": ip})
    return tokens


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, request: Request, db: Session = Depends(get_db)):
    """Rotate: every refresh token works exactly once and is swapped for a new one."""
    ip = client_ip(request)
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(body.refresh_token))
    )
    if session is None:
        raise _invalid_refresh_token()

    if session.revoked_at is not None:
        # An already-used token came back: assume it was stolen and kill the whole login.
        _revoke_family(db, session.family_id)
        db.commit()
        log.warning(
            "refresh_token_reuse",
            extra={
                "event": "refresh_token_reuse",
                "user_id": str(session.user_id),
                "family_id": str(session.family_id),
                "ip": ip,
            },
        )
        raise _invalid_refresh_token()

    if as_utc(session.expires_at) <= utcnow():
        raise _invalid_refresh_token()

    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        raise _invalid_refresh_token()

    session.revoked_at = utcnow()  # the presented token is now spent
    tokens = _issue_tokens(db, user, session.family_id, request)
    db.commit()
    log.info("token_refreshed", extra={"event": "token_refreshed", "user_id": str(user.id)})
    return tokens


@router.post("/logout", status_code=204)
def logout(body: RefreshIn, request: Request, db: Session = Depends(get_db)):
    """Revoke the whole login. Always 204, so the endpoint cannot be used to probe tokens."""
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(body.refresh_token))
    )
    if session is not None:
        _revoke_family(db, session.family_id)
        db.commit()
        log.info("logout", extra={"event": "logout", "user_id": str(session.user_id)})
    return Response(status_code=204)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": str(user.id), "email": decrypt_pii(user.email_encrypted), "role": user.role}
