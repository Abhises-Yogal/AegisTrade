import jwt
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.deps import require_role
from app.models import User
from app.security import create_access_token

PASSWORD = "correct-horse-battery-staple"


def sign_up(client, email="alice@example.com"):
    client.post(
        "/auth/register", json={"full_name": "Alice Example", "email": email, "password": PASSWORD}
    )
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    return response.json()["access_token"]


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ------------------------------------------------------------ login response
def test_login_returns_a_bearer_access_token(client):
    client.post(
        "/auth/register",
        json={"full_name": "Alice Example", "email": "alice@example.com", "password": PASSWORD},
    )
    body = client.post(
        "/auth/login", json={"email": "alice@example.com", "password": PASSWORD}
    ).json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_ttl_min * 60
    assert jwt.get_unverified_header(body["access_token"])["alg"] == "HS256"


# ---------------------------------------------------------- get_current_user
def test_me_requires_a_token(client):
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_rejects_garbage_token(client):
    assert client.get("/auth/me", headers=bearer("not.a.jwt")).status_code == 401


def test_me_returns_decrypted_profile(client):
    token = sign_up(client)
    response = client.get("/auth/me", headers=bearer(token))
    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"
    assert response.json()["role"] == "user"


def test_token_for_a_deleted_user_is_rejected(client):
    ghost = create_access_token(
        "22222222-2222-2222-2222-222222222222", "user", "33333333-3333-3333-3333-333333333333"
    )
    assert client.get("/auth/me", headers=bearer(ghost)).status_code == 401


def test_disabled_user_loses_access_immediately(client, db):
    token = sign_up(client)
    user = db.query(User).one()
    user.status = "disabled"
    db.commit()
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401


# -------------------------------------------------------------- require_role
def make_probe_app() -> FastAPI:
    probe = FastAPI()

    @probe.get("/admin-only")
    def admin_only(user: User = Depends(require_role("admin"))):
        return {"ok": True}

    return probe


def test_require_role_blocks_normal_users(client):
    token = sign_up(client)
    probe = TestClient(make_probe_app())
    assert probe.get("/admin-only", headers=bearer(token)).status_code == 403
    assert probe.get("/admin-only").status_code == 401


def test_require_role_allows_admins(client, db):
    token = sign_up(client)
    user = db.query(User).one()
    user.role = "admin"
    db.commit()
    probe = TestClient(make_probe_app())
    assert probe.get("/admin-only", headers=bearer(token)).status_code == 200


def test_demoted_admin_loses_access_even_with_old_token(client, db):
    token = sign_up(client)
    user = db.query(User).one()
    user.role = "admin"
    db.commit()
    probe = TestClient(make_probe_app())
    assert probe.get("/admin-only", headers=bearer(token)).status_code == 200
    user.role = "user"
    db.commit()
    assert probe.get("/admin-only", headers=bearer(token)).status_code == 403
