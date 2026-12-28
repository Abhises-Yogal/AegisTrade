import json

from app import audit
from app.models import AuditLog, User
from tests.conftest import TEST_CLIENT_IP

PASSWORD = "correct-horse-battery-staple"
WRONG = "definitely-not-the-password"
EMAIL = "alice@example.com"


def register(client, email=EMAIL):
    return client.post(
        "/auth/register", json={"full_name": "Alice Example", "email": email, "password": PASSWORD}
    )


def login(client, password=PASSWORD, email=EMAIL):
    return client.post("/auth/login", json={"email": email, "password": password})


def events(db):
    return [row.event_type for row in db.query(AuditLog).order_by(AuditLog.id)]


def test_registration_is_audited(client, db):
    register(client)
    row = db.query(AuditLog).one()
    assert row.event_type == "user_registered"
    assert row.actor_id == db.query(User).one().id
    assert row.actor_role == "user"
    assert str(row.ip) == TEST_CLIENT_IP


def test_duplicate_registration_is_audited_without_an_actor(client, db):
    register(client)
    register(client)
    assert events(db) == ["user_registered", "register_duplicate"]
    assert db.query(AuditLog).order_by(AuditLog.id.desc()).first().actor_id is None


def test_login_success_and_failure_are_audited(client, db):
    register(client)
    login(client, WRONG)
    login(client)
    assert events(db) == ["user_registered", "login_failed", "login_success"]
    failed = db.query(AuditLog).filter_by(event_type="login_failed").one()
    assert failed.event_metadata == {"attempts": 1}


def test_unknown_account_login_is_audited_without_an_actor(client, db):
    login(client, email="nobody@example.com")
    row = db.query(AuditLog).one()
    assert row.event_type == "login_failed"
    assert row.actor_id is None
    assert row.event_metadata == {"reason": "unknown_account"}


def test_lockout_sequence_is_audited(client, db):
    register(client)
    for _ in range(5):
        login(client, WRONG)
    login(client)  # refused while locked
    seen = events(db)
    assert seen.count("login_failed") == 5
    assert seen.count("account_locked") == 1
    assert seen[-1] == "login_blocked"


def test_refresh_reuse_and_logout_are_audited(client, db):
    register(client)
    first = login(client).json()
    client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})  # replay
    seen = events(db)
    assert "token_refreshed" in seen
    assert seen[-1] == "refresh_token_reuse"
    reuse = db.query(AuditLog).filter_by(event_type="refresh_token_reuse").one()
    assert reuse.actor_id is not None and "family_id" in reuse.event_metadata

    third = login(client).json()
    client.post("/auth/logout", json={"refresh_token": third["refresh_token"]})
    assert events(db)[-1] == "logout"


def test_the_chain_stays_valid_after_a_busy_session(client, db):
    register(client)
    for _ in range(3):
        login(client, WRONG)
    tokens = login(client).json()
    client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    client.post("/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    result = audit.verify_chain(db)
    assert result.ok
    assert result.rows_checked >= 7


def test_no_secrets_or_pii_reach_the_audit_log(client, db):
    register(client)
    tokens = login(client).json()
    login(client, WRONG)
    client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    dump = json.dumps(
        [
            [row.event_type, row.event_metadata, str(row.actor_id), str(row.ip)]
            for row in db.query(AuditLog)
        ]
    )
    for secret in (PASSWORD, WRONG, EMAIL, tokens["refresh_token"], tokens["access_token"]):
        assert secret not in dump
