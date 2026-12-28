"""Checks that only make sense on a real PostgreSQL (triggers, constraints, column types)."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app import audit
from app.db import Base, SessionLocal, engine
from app.models import User, UserSession
from app.security import utcnow
from tests.conftest import alembic_config

pytestmark = pytest.mark.postgres

HASH = "a" * 64


def make_user(**overrides):
    fields = {"email_hash": HASH, "email_encrypted": "enc", "password_hash": "hash"}
    return User(**{**fields, **overrides})


# ------------------------------------------------------- migration == models
def test_migrated_schema_matches_the_orm_models():
    inspector = inspect(engine)
    assert set(inspector.get_table_names()) == {t.name for t in Base.metadata.sorted_tables} | {
        "alembic_version"
    }
    for table in Base.metadata.sorted_tables:
        database = {c["name"]: c["nullable"] for c in inspector.get_columns(table.name)}
        model = {c.name: c.nullable for c in table.columns}
        assert database.keys() == model.keys(), f"column mismatch in {table.name}"
        for name, nullable in model.items():
            assert database[name] == nullable, f"nullability differs: {table.name}.{name}"


def test_postgres_specific_column_types_are_used():
    types = {
        (row[0], row[1]): row[2]
        for row in engine.connect().execute(
            text(
                "SELECT table_name, column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = 'public'"
            )
        )
    }
    assert types[("sessions", "ip")] == "inet"
    assert types[("audit_log", "ip")] == "inet"
    assert types[("audit_log", "metadata")] == "jsonb"
    assert types[("users", "created_at")] == "timestamp with time zone"


def test_migration_downgrades_and_upgrades_cleanly():
    from alembic import command

    command.downgrade(alembic_config(), "base")
    assert "users" not in inspect(engine).get_table_names()
    command.upgrade(alembic_config(), "head")
    assert "users" in inspect(engine).get_table_names()


# --------------------------------------------------- append-only enforcement
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_log SET event_type = 'tampered'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
        "UPDATE audit_chain_checks SET ok = true",
        "DELETE FROM audit_chain_checks",
    ],
)
def test_audit_tables_refuse_modification_even_for_the_owner(db, statement):
    audit.log_event(db, "seed")
    db.add_all([])
    audit.run_integrity_check(db)
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text(statement))
    db.rollback()


# --------------------------------------------------------- CHECK constraints
@pytest.mark.parametrize(
    "overrides",
    [
        {"role": "superuser"},
        {"status": "banned"},
        {"failed_attempts": -1},
        {"email_hash": "not-hex-" + "z" * 56},
        {"mfa_enabled": True},  # MFA on without a secret
    ],
)
def test_users_check_constraints_reject_bad_rows(db, overrides):
    db.add(make_user(**overrides))
    with pytest.raises(IntegrityError):
        db.commit()


def test_session_revoke_columns_must_be_set_together(db):
    user = make_user()
    db.add(user)
    db.commit()
    now = utcnow()
    db.add(
        UserSession(
            user_id=user.id,
            family_id=user.id,
            token_hash="b" * 64,
            ip="203.0.113.9",
            created_at=now,
            expires_at=now.replace(year=now.year + 1),
            revoked_at=now,  # revoked, but no reason
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()


def test_session_ip_must_be_a_real_address(db):
    user = make_user()
    db.add(user)
    db.commit()
    now = utcnow()
    db.add(
        UserSession(
            user_id=user.id,
            family_id=user.id,
            token_hash="c" * 64,
            ip="not-an-ip",
            created_at=now,
            expires_at=now.replace(year=now.year + 1),
        )
    )
    with pytest.raises(DBAPIError):
        db.commit()


# ------------------------------------------------------------- concurrency
def test_concurrent_writers_cannot_fork_the_audit_chain(db):
    def write(worker: int) -> None:
        for n in range(5):
            with SessionLocal() as session:
                audit.log_event(session, "concurrent", metadata={"worker": worker, "n": n})
                session.commit()

    with ThreadPoolExecutor(max_workers=8) as pool:
        for future in [pool.submit(write, worker) for worker in range(8)]:
            future.result()  # re-raises any unique-violation from a forked chain

    result = audit.verify_chain(db)
    assert result.ok
    assert result.rows_checked == 40
