"""Helpers that act like an attacker with direct database access."""

from sqlalchemy import text

from app.models import AuditLog


def _bypass_append_only_triggers(db) -> None:
    """On PostgreSQL the audit table refuses UPDATE/DELETE, so a superuser attacker would first
    switch triggers off. Doing the same here lets tests prove the *chain* still catches them."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL session_replication_role = replica"))


def tamper_audit_row(db, row_id: int, **changes) -> None:
    _bypass_append_only_triggers(db)
    row = db.get(AuditLog, row_id)
    for field, value in changes.items():
        setattr(row, field, value)
    db.commit()


def delete_audit_rows(db, *row_ids: int) -> None:
    _bypass_append_only_triggers(db)
    for row_id in row_ids:
        db.delete(db.get(AuditLog, row_id))
    db.commit()
