from app.models import User, UserSession
from app.security import decrypt_pii

PASSWORD = "correct-horse-battery-staple"
EMAIL = "alice@example.com"


def register(client, **overrides):
    payload = {"full_name": "Aarav Rai", "email": EMAIL, "password": PASSWORD, **overrides}
    return client.post("/auth/register", json=payload)


def login(client):
    return client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).json()


def test_full_name_is_required(client):
    response = client.post("/auth/register", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 422


def test_blank_or_oversized_name_is_rejected(client):
    assert register(client, full_name="   ").status_code == 422
    assert register(client, full_name="x" * 101).status_code == 422


def test_name_is_trimmed_and_stored_encrypted(client, db):
    assert register(client, full_name="  Aarav Rai  ").status_code == 201
    user = db.query(User).one()
    assert "Aarav" not in user.full_name_encrypted
    assert decrypt_pii(user.full_name_encrypted) == "Aarav Rai"


def test_me_returns_the_decrypted_name(client):
    register(client)
    token = login(client)["access_token"]
    body = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert body["full_name"] == "Aarav Rai"
    assert body["email"] == EMAIL


def test_last_login_is_recorded_only_on_success(client, db):
    register(client)
    client.post("/auth/login", json={"email": EMAIL, "password": "wrong-password-123"})
    assert db.query(User).one().last_login_at is None
    login(client)
    db.expire_all()
    assert db.query(User).one().last_login_at is not None


def test_new_users_get_timestamps_and_mfa_off(client, db):
    register(client)
    user = db.query(User).one()
    assert user.created_at is not None and user.updated_at is not None
    assert user.mfa_enabled is False


def test_revoked_sessions_record_why(client, db):
    register(client)
    first = login(client)
    second = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]}).json()
    reasons = lambda: sorted(  # noqa: E731
        (s.revoke_reason or "active") for s in db.query(UserSession).all()
    )
    db.expire_all()
    assert reasons() == ["active", "rotated"]

    client.post("/auth/logout", json={"refresh_token": second["refresh_token"]})
    db.expire_all()
    assert reasons() == ["logout", "rotated"]


def test_reuse_detection_records_its_reason(client, db):
    register(client)
    first = login(client)
    client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})  # replay
    db.expire_all()
    reasons = {s.revoke_reason for s in db.query(UserSession).all()}
    assert reasons == {"rotated", "reuse_detected"}
