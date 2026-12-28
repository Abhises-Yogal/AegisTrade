import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

# INET on PostgreSQL; plain text on SQLite so the fast unit tests keep working.
IPAddress = INET().with_variant(String(45), "sqlite")
JSONDocument = JSONB().with_variant(JSON(), "sqlite")
BigIntPK = BigInteger().with_variant(Integer, "sqlite")  # SQLite only auto-increments INTEGER keys


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Keyed hash of the normalised email: unique constraint + lookup without decrypting.
    email_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email_encrypted: Mapped[str] = mapped_column(String)  # AES-256-GCM
    password_hash: Mapped[str] = mapped_column(String)  # Argon2id
    mfa_secret_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)
    role: Mapped[str] = mapped_column(String(16), default="user")  # user | admin
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | disabled
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    full_name_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)  # AES-256-GCM
    phone_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)  # AES-256-GCM
    password_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    mfa_enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_last_counter: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class UserSession(Base):
    """One row per issued refresh token. Rows that share a family_id belong to one login."""

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # SHA-256
    ip: Mapped[str] = mapped_column(IPAddress)
    user_agent: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # rotated | logout | reuse_detected | admin_terminated | defense_engine | password_change
    revoke_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)


class AuditLog(Base):
    """Append-only, hash-chained security log (see app/audit.py for the recipe)."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    prev_hash: Mapped[str] = mapped_column(String(64), unique=True)  # unique => no forked chain
    entry_hash: Mapped[str] = mapped_column(String(64), unique=True)
    entry_hmac: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)  # deliberately no FK
    actor_role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    ip: Mapped[str | None] = mapped_column(IPAddress, nullable=True)
    event_metadata: Mapped[dict] = mapped_column("metadata", JSONDocument, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditChainCheck(Base):
    """Result of each integrity run. Also anchors the chain head to detect truncation."""

    __tablename__ = "audit_chain_checks"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    rows_checked: Mapped[int] = mapped_column(BigInteger)
    head_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    head_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean)
    first_bad_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
