import logging
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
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

# Operational log (shipped to ELK in Week 13). The tamper-evident record is the audit chain.
# Never log or audit passwords, tokens or email addresses.
log = logging.getLogger("aegis.auth")

router = APIRouter(prefix="/auth", tags=["auth"])

_WARNING_EVENTS = {"login_failed", "login_blocked", "account_locked", "refresh_token_reuse"}


def _record(db: Session, event: str, *, user: User | None = None, ip: str, **metadata) -> None:
    """Write an audit-chain entry (committed with the caller's transaction) and a log line."""
    audit.log_event(
        db,
        event,
        actor_id=user.id if user else None,
        actor_role=user.role if user else None,
        ip=ip,
        metadata=metadata,
    )
    extra = {"event": event, "ip": ip, **metadata}
    if user:
        extra["user_id"] = str(user.id)
    log.log(logging.WARNING if event in _WARNING_EVENTS else logging.INFO, event, extra=extra)


def _invalid_credentials() -> HTTPException:
    # One message for every failure reason, so responses reveal nothing.
    return HTTPException(status_code=401, detail="Invalid credentials")


def _invalid_refresh_token() -> HTTPException:
    return HTTPException(status_code=401, detail="Invalid refresh token")


def _revoke_family(db: Session, family_id: uuid.UUID, reason: str) -> None:
    now = utcnow()
    live = select(UserSession).where(
        UserSession.family_id == family_id, UserSession.revoked_at.is_(None)
    )
    for session in db.scalars(live):
        session.revoked_at = now
        session.revoke_reason = reason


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
    ip = client_ip(request)
    message = {"detail": "If the email is valid, the account has been created."}
    user = User(
        email_hash=email_lookup_hash(body.email),
        email_encrypted=encrypt_pii(body.email),
        full_name_encrypted=encrypt_pii(body.full_name),
        password_hash=hash_password(body.password),  # hashed before the insert on every path
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        _record(db, "register_duplicate", ip=ip)
        db.commit()
        return message  # identical to the success response: no account enumeration
    _record(db, "user_registered", user=user, ip=ip)
    db.commit()
    return message


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    user = db.scalar(select(User).where(User.email_hash == email_lookup_hash(body.email)))

    if user is None:
        verify_password(DUMMY_HASH, body.password)  # equalise timing with the real path
        _record(db, "login_failed", ip=ip, reason="unknown_account")
        db.commit()
        raise _invalid_credentials()

    now = utcnow()
    locked = user.locked_until is not None and as_utc(user.locked_until) > now
    if user.status != "active" or locked:
        _record(db, "login_blocked", user=user, ip=ip)
        db.commit()
        raise _invalid_credentials()  # same response: do not reveal that the account is locked

    if not verify_password(user.password_hash, body.password):
        user.failed_attempts += 1
        _record(db, "login_failed", user=user, ip=ip, attempts=user.failed_attempts)
        if user.failed_attempts >= settings.max_failed_attempts:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            _record(db, "account_locked", user=user, ip=ip)
        db.commit()
        raise _invalid_credentials()

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)  # upgrade old hashes transparently
    family_id = uuid.uuid4()  # new login = new token family
    tokens = _issue_tokens(db, user, family_id, request)
    _record(db, "login_success", user=user, ip=ip, family_id=str(family_id))
    db.commit()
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
        _revoke_family(db, session.family_id, "reuse_detected")
        owner = db.get(User, session.user_id)
        _record(db, "refresh_token_reuse", user=owner, ip=ip, family_id=str(session.family_id))
        db.commit()
        raise _invalid_refresh_token()

    if as_utc(session.expires_at) <= utcnow():
        raise _invalid_refresh_token()

    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        raise _invalid_refresh_token()

    session.revoked_at = utcnow()  # the presented token is now spent
    session.revoke_reason = "rotated"
    tokens = _issue_tokens(db, user, session.family_id, request)
    _record(db, "token_refreshed", user=user, ip=ip, family_id=str(session.family_id))
    db.commit()
    return tokens


@router.post("/logout", status_code=204)
def logout(body: RefreshIn, request: Request, db: Session = Depends(get_db)):
    """Revoke the whole login. Always 204, so the endpoint cannot be used to probe tokens."""
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(body.refresh_token))
    )
    if session is not None:
        _revoke_family(db, session.family_id, "logout")
        owner = db.get(User, session.user_id)
        _record(db, "logout", user=owner, ip=client_ip(request), family_id=str(session.family_id))
        db.commit()
    return Response(status_code=204)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    full_name = decrypt_pii(user.full_name_encrypted) if user.full_name_encrypted else None
    return {
        "id": str(user.id),
        "email": decrypt_pii(user.email_encrypted),
        "full_name": full_name,
        "role": user.role,
    }
