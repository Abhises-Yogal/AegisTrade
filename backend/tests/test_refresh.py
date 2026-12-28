from datetime import timedelta

from app.models import User, UserSession
from app.security import hash_token, utcnow

PASSWORD = "correct-horse-battery-staple"


def login(client, email="alice@example.com"):
    client.post(
        "/auth/register", json={"full_name": "Alice Example", "email": email, "password": PASSWORD}
    )
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return response.json()


def refresh(client, token):
    return client.post("/auth/refresh", json={"refresh_token": token})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_returns_access_and_refresh_tokens(client):
    tokens = login(client)
    assert tokens["access_token"] and tokens["refresh_token"]
    assert tokens["access_token"] != tokens["refresh_token"]


def test_refresh_token_is_stored_only_as_a_hash(client, db):
    tokens = login(client)
    row = db.query(UserSession).one()
    assert row.token_hash == hash_token(tokens["refresh_token"])
    assert tokens["refresh_token"] not in row.token_hash
    assert str(row.ip) == "203.0.113.9"


def test_refresh_rotates_the_token_within_one_family(client, db):
    first = login(client)
    second = refresh(client, first["refresh_token"]).json()
    assert second["refresh_token"] != first["refresh_token"]
    old, new = db.query(UserSession).order_by(UserSession.created_at).all()
    assert old.family_id == new.family_id
    assert old.revoked_at is not None
    assert new.revoked_at is None


def test_new_access_token_from_refresh_works(client):
    first = login(client)
    second = refresh(client, first["refresh_token"]).json()
    assert client.get("/auth/me", headers=bearer(second["access_token"])).status_code == 200


def test_reusing_a_rotated_token_revokes_the_whole_family(client):
    first = login(client)
    second = refresh(client, first["refresh_token"]).json()
    # The attacker replays the OLD token...
    assert refresh(client, first["refresh_token"]).status_code == 401
    # ...so even the legitimate newest token and its access token are dead.
    assert refresh(client, second["refresh_token"]).status_code == 401
    assert client.get("/auth/me", headers=bearer(second["access_token"])).status_code == 401


def test_other_logins_of_the_same_user_survive_a_reuse_attack(client):
    laptop = login(client)
    phone = client.post(
        "/auth/login", json={"email": "alice@example.com", "password": PASSWORD}
    ).json()
    refresh(client, laptop["refresh_token"])
    refresh(client, laptop["refresh_token"])  # replay -> laptop family revoked
    assert refresh(client, phone["refresh_token"]).status_code == 200


def test_unknown_refresh_token_is_rejected(client):
    assert refresh(client, "definitely-not-a-real-token").status_code == 401


def test_expired_refresh_token_is_rejected(client, db):
    tokens = login(client)
    row = db.query(UserSession).one()
    row.created_at = utcnow() - timedelta(days=8)  # the database requires expires_at > created_at
    row.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert refresh(client, tokens["refresh_token"]).status_code == 401


def test_refresh_is_refused_for_a_disabled_user(client, db):
    tokens = login(client)
    user = db.query(User).one()
    user.status = "disabled"
    db.commit()
    assert refresh(client, tokens["refresh_token"]).status_code == 401


def test_logout_revokes_refresh_and_access_tokens(client):
    tokens = login(client)
    response = client.post("/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 204
    assert refresh(client, tokens["refresh_token"]).status_code == 401
    assert client.get("/auth/me", headers=bearer(tokens["access_token"])).status_code == 401


def test_logout_with_unknown_token_is_still_204(client):
    assert client.post("/auth/logout", json={"refresh_token": "nope"}).status_code == 204


def test_empty_refresh_token_is_a_validation_error(client):
    assert client.post("/auth/refresh", json={"refresh_token": ""}).status_code == 422
