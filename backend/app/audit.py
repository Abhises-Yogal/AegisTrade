"""Tamper-evident audit log.

Every entry is chained to the one before it:

    entry_hash = SHA256( prev_hash || canonical_json(entry) )
    entry_hmac = HMAC-SHA256( AUDIT_HMAC_KEY, entry_hash )

Editing or deleting a row breaks the chain; recomputing the hashes after an edit still fails
the HMAC, because the key is not in the database. UNIQUE(prev_hash) stops the chain forking.
Never put passwords, tokens, email addresses or floats in `metadata`.
"""

import hashlib
import hmac
import ipaddress
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .models import AuditChainCheck, AuditLog
from .security import as_utc, sign_audit_hash, utcnow

GENESIS_HASH = "0" * 64
_ADVISORY_LOCK_KEY = 827364  # serialises writers on PostgreSQL so the chain cannot fork


def _timestamp(value: datetime) -> str:
    """UTC ISO-8601 with microseconds, always derived from the stored value."""
    return as_utc(value).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _ip_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, ipaddress.IPv4Interface | ipaddress.IPv6Interface):
        value = value.ip
    return str(ipaddress.ip_address(str(value).split("/")[0]))


def _entry(
    event_type: str,
    actor_id: Any,
    actor_role: str | None,
    ip: Any,
    metadata: dict[str, Any],
    created_at: datetime,
) -> dict[str, Any]:
    return {
        "event_type": event_type,
        "actor_id": str(actor_id) if actor_id else None,
        "actor_role": actor_role,
        "ip": _ip_text(ip),
        "metadata": metadata,
        "created_at": _timestamp(created_at),
    }


def _canonical(entry: dict[str, Any]) -> str:
    return json.dumps(entry, sort_keys=True, separators=(",", ":"))


def chain_hash(prev_hash: str, entry: dict[str, Any]) -> str:
    return hashlib.sha256((prev_hash + _canonical(entry)).encode()).hexdigest()


def log_event(
    db: Session,
    event_type: str,
    *,
    actor_id: Any = None,
    actor_role: str | None = None,
    ip: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Append one entry to the chain inside the caller's transaction (the caller commits)."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _ADVISORY_LOCK_KEY})

    last = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev_hash = last.entry_hash if last else GENESIS_HASH
    created_at = utcnow()
    meta = metadata or {}

    entry_hash = chain_hash(
        prev_hash, _entry(event_type, actor_id, actor_role, ip, meta, created_at)
    )
    row = AuditLog(
        prev_hash=prev_hash,
        entry_hash=entry_hash,
        entry_hmac=sign_audit_hash(entry_hash),
        event_type=event_type,
        actor_id=actor_id,
        actor_role=actor_role,
        ip=ip,
        event_metadata=meta,
        created_at=created_at,
    )
    db.add(row)
    db.flush()  # make this row visible to the next log_event in the same transaction
    return row


@dataclass(frozen=True)
class ChainResult:
    ok: bool
    rows_checked: int
    head_id: int | None
    head_hash: str | None
    first_bad_id: int | None = None
    detail: str | None = None


def verify_chain(db: Session) -> ChainResult:
    """Walk the whole chain from the first entry and report the first problem found."""
    prev_hash = GENESIS_HASH
    checked = 0
    head_id: int | None = None
    head_hash: str | None = None

    rows = db.scalars(select(AuditLog).order_by(AuditLog.id).execution_options(yield_per=500))
    for row in rows:
        problem = None
        if row.prev_hash != prev_hash:
            problem = "chain link broken (an entry was removed, reordered or inserted)"
        else:
            entry = _entry(
                row.event_type,
                row.actor_id,
                row.actor_role,
                row.ip,
                row.event_metadata,
                row.created_at,
            )
            if row.entry_hash != chain_hash(prev_hash, entry):
                problem = "entry content was modified"
            elif not hmac.compare_digest(row.entry_hmac, sign_audit_hash(row.entry_hash)):
                problem = "signature invalid (hashes were recomputed without the signing key)"
        if problem:
            return ChainResult(False, checked, head_id, head_hash, row.id, problem)
        prev_hash, head_id, head_hash = row.entry_hash, row.id, row.entry_hash
        checked += 1
    return ChainResult(True, checked, head_id, head_hash)


def run_integrity_check(db: Session) -> ChainResult:
    """Verify the chain, also prove nothing previously verified has vanished, and record the
    outcome. Truncating the tail of a chain leaves it internally consistent, so each run
    checks that the head recorded by the previous successful run is still there."""
    result = verify_chain(db)

    if result.ok:
        previous = db.scalar(
            select(AuditChainCheck)
            .where(AuditChainCheck.ok.is_(True), AuditChainCheck.head_id.is_not(None))
            .order_by(AuditChainCheck.id.desc())
            .limit(1)
        )
        if previous is not None:
            anchor = db.get(AuditLog, previous.head_id)
            if anchor is None or anchor.entry_hash != previous.head_hash:
                result = ChainResult(
                    False,
                    result.rows_checked,
                    result.head_id,
                    result.head_hash,
                    previous.head_id,
                    "entries verified earlier are missing (log truncated)",
                )

    db.add(
        AuditChainCheck(
            rows_checked=result.rows_checked,
            head_id=result.head_id,
            head_hash=result.head_hash,
            ok=result.ok,
            first_bad_id=result.first_bad_id,
            detail=result.detail,
        )
    )
    db.commit()
    return result
