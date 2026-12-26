import base64
import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import settings

JWT_ALGORITHM = "HS256"  # pinned: tokens signed with any other algorithm are rejected

# Parameters from the project proposal: 64 MB memory, 3 iterations, parallelism 4.
_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)

# Verified against when a login names an unknown user, so both paths take similar time.
DUMMY_HASH = _hasher.hash("dummy-password-for-timing-equalisation")


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC. PostgreSQL returns aware ones."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(hashed: str, password: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(hashed: str) -> bool:
    """True when the stored hash uses weaker parameters than the current policy."""
    return _hasher.check_needs_rehash(hashed)


# ---------------------------------------------------------------------- PII
def _key(b64: str) -> bytes:
    key = base64.b64decode(b64)
    if len(key) != 32:
        raise ValueError("key must be exactly 32 bytes (base64 encoded)")
    return key


def normalize_email(email: str) -> str:
    return email.strip().lower()


def email_lookup_hash(email: str) -> str:
    """Keyed HMAC-SHA256 of the normalised email.

    Stronger than a plain SHA-256: if the database leaks, emails cannot be
    brute-forced offline without the HMAC key.
    """
    digest = hmac.new(_key(settings.hmac_key), normalize_email(email).encode(), hashlib.sha256)
    return digest.hexdigest()


def encrypt_pii(plaintext: str) -> str:
    """AES-256-GCM. Output is base64(nonce || ciphertext || tag)."""
    nonce = os.urandom(12)  # unique per encryption
    ciphertext = AESGCM(_key(settings.pii_key)).encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ciphertext).decode()


def decrypt_pii(token: str) -> str:
    raw = base64.b64decode(token)
    return AESGCM(_key(settings.pii_key)).decrypt(raw[:12], raw[12:], None).decode()


# ------------------------------------------------------------- access tokens
def create_access_token(user_id: str, role: str, family_id: str) -> str:
    """Short-lived (default 15 min) signed JWT. The role claim is informational only:
    authorisation always re-reads the role from the database. `sid` ties the token to a login
    session (refresh-token family) so logging out or token theft detection kills it at once."""
    now = utcnow()
    payload = {
        "sub": user_id,
        "role": role,
        "sid": family_id,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_ttl_min),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Validate signature, algorithm, expiry, issuer and audience. Raises jwt.PyJWTError."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[JWT_ALGORITHM],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["exp", "iat", "sub", "aud", "iss", "sid"]},
    )


# ------------------------------------------------------------ refresh tokens
def new_refresh_token() -> str:
    """Opaque 384-bit random token. Only its SHA-256 hash is ever stored."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# -------------------------------------------------------------- audit signing
def sign_audit_hash(entry_hash: str) -> str:
    """HMAC-SHA256 of an audit entry hash. The key lives outside the database, so someone who
    can edit rows still cannot forge a valid signature."""
    return hmac.new(_key(settings.audit_hmac_key), entry_hash.encode(), hashlib.sha256).hexdigest()
