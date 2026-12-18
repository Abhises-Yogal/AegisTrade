import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import User, UserSession


def make_user(email_hash: str = "a" * 64) -> User:
    return User(email_hash=email_hash, email_encrypted="enc", password_hash="hash")


def test_user_defaults(db):
    user = make_user()
    db.add(user)
    db.commit()
    assert isinstance(user.id, uuid.UUID)
    assert user.role == "user"
    assert user.status == "active"
    assert user.failed_attempts == 0
    assert user.locked_until is None


def test_email_hash_must_be_unique(db):
    db.add(make_user())
    db.commit()
    db.add(make_user())
    with pytest.raises(IntegrityError):
        db.commit()


def test_session_links_to_user(db):
    user = make_user()
    db.add(user)
    db.commit()
    now = datetime.now(UTC)
    db.add(
        UserSession(
            user_id=user.id,
            family_id=uuid.uuid4(),
            token_hash="b" * 64,
            ip="127.0.0.1",
            created_at=now,
            expires_at=now + timedelta(days=7),
        )
    )
    db.commit()
    stored = db.query(UserSession).one()
    assert stored.user_id == user.id
    assert stored.revoked_at is None
