import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import client_ip, get_current_user
from ..models import User
from ..schemas import LoginIn, RegisterIn, TokenOut
from ..security import (
    DUMMY_HASH,
    as_utc,
    create_access_token,
    decrypt_pii,
    email_lookup_hash,
    encrypt_pii,
    hash_password,
    needs_rehash,
    utcnow,
    verify_password,
)

# Security events go to a dedicated logger (shipped to ELK in Week 13).
# Never log passwords or email addresses.
log = logging.getLogger("aegis.auth")

router = APIRouter(prefix="/auth", tags=["auth"])


def _invalid_credentials() -> HTTPException:
    # One message for every failure reason, so responses reveal nothing.
    return HTTPException(status_code=401, detail="Invalid credentials")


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
    db.commit()
    log.info("login_success", extra={"event": "login_success", "user_id": str(user.id), "ip": ip})

    return TokenOut(
        access_token=create_access_token(str(user.id), user.role),
        expires_in=settings.access_ttl_min * 60,
    )


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": str(user.id), "email": decrypt_pii(user.email_encrypted), "role": user.role}
