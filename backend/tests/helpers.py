"""Helpers that act like an attacker with direct database access."""

from app.models import AuditLog


def tamper_audit_row(db, row_id: int, **changes) -> None:
    row = db.get(AuditLog, row_id)
    for field, value in changes.items():
        setattr(row, field, value)
    db.commit()


def delete_audit_rows(db, *row_ids: int) -> None:
    for row_id in row_ids:
        db.delete(db.get(AuditLog, row_id))
    db.commit()
