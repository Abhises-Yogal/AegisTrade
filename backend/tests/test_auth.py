from datetime import timedelta

from app.models import User
from app.security import decrypt_pii, utcnow

PASSWORD = "correct-horse-battery-staple"
WRONG = "definitely-not-the-password"


def register(client, email="alice@example.com", password=PASSWORD):
    return client.post(
        "/auth/register", json={"full_name": "Alice Example", "email": email, "password": password}
    )


def login(client, email="alice@example.com", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def get_user(db) -> User:
    return db.query(User).one()


# ------------------------------------------------------------- registration
def test_register_then_login_happy_path(client):
    assert register(client).status_code == 201
    response = login(client)
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_duplicate_registration_is_indistinguishable_from_success(client):
    first = register(client)
    second = register(client)
    assert (first.status_code, first.json()) == (second.status_code, second.json())


def test_email_uniqueness_ignores_case(client, db):
    register(client, "alice@example.com")
    register(client, "ALICE@Example.com")
    assert db.query(User).count() == 1


def test_short_password_is_rejected(client):
    assert register(client, password="short").status_code == 422


def test_oversized_password_is_rejected(client):
    assert register(client, password="x" * 129).status_code == 422


def test_invalid_email_is_rejected(client):
    assert register(client, email="not-an-email").status_code == 422


def test_pii_and_password_are_protected_at_rest(client, db):
    register(client)
    user = get_user(db)
    assert "alice@example.com" not in user.email_encrypted
    assert decrypt_pii(user.email_encrypted) == "alice@example.com"
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


# -------------------------------------------------------------------- login
def test_wrong_password_returns_401(client):
    register(client)
    assert login(client, password=WRONG).status_code == 401


def test_unknown_user_and_wrong_password_look_identical(client):
    register(client)
    wrong_password = login(client, password=WRONG)
    unknown_user = login(client, email="nobody@example.com")
    assert (wrong_password.status_code, wrong_password.json()) == (
        unknown_user.status_code,
        unknown_user.json(),
    )


def test_account_locks_after_max_failed_attempts(client, db):
    register(client)
    for _ in range(5):
        assert login(client, password=WRONG).status_code == 401
    assert get_user(db).locked_until is not None
    # Even the correct password is refused while locked, with the same generic response.
    response = login(client)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials"}


def test_lock_expires(client, db):
    register(client)
    for _ in range(5):
        login(client, password=WRONG)
    user = get_user(db)
    user.locked_until = utcnow() - timedelta(minutes=1)
    db.commit()
    assert login(client).status_code == 200


def test_successful_login_resets_failed_attempts(client, db):
    register(client)
    login(client, password=WRONG)
    login(client, password=WRONG)
    assert get_user(db).failed_attempts == 2
    assert login(client).status_code == 200
    db.expire_all()
    assert get_user(db).failed_attempts == 0


def test_disabled_account_cannot_log_in(client, db):
    register(client)
    user = get_user(db)
    user.status = "disabled"
    db.commit()
    assert login(client).status_code == 401
