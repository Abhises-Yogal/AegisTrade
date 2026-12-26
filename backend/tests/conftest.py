import base64
import os

# Test configuration must exist before the app (and its settings) is imported.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_tmp.db")
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-123456")
os.environ.setdefault("PII_KEY", base64.b64encode(b"k" * 32).decode())
os.environ.setdefault("HMAC_KEY", base64.b64encode(b"h" * 32).decode())
os.environ.setdefault("AUDIT_HMAC_KEY", base64.b64encode(b"a" * 32).decode())

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

TEST_CLIENT_IP = "203.0.113.9"  # documentation address range (RFC 5737)


class FixedClientIP:
    """ASGI wrapper that gives every request a realistic peer address (TestClient sends
    the non-IP string "testclient", which cannot be stored in an INET column)."""

    def __init__(self, wrapped, host: str):
        self.wrapped = wrapped
        self.host = host

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            scope = {**scope, "client": (self.host, 50000)}
        await self.wrapped(scope, receive, send)


@pytest.fixture
def _tables():
    """Fresh, empty tables for every test."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def db(_tables):
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client(_tables):
    with TestClient(FixedClientIP(app, TEST_CLIENT_IP)) as test_client:
        yield test_client
