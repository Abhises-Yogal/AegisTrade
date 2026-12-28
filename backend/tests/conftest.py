import base64
import os
from pathlib import Path

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
USE_POSTGRES = TEST_DATABASE_URL.startswith("postgresql")

if USE_POSTGRES:
    from sqlalchemy.engine import make_url

    database_name = make_url(TEST_DATABASE_URL).database or ""
    if not database_name.endswith("_test"):
        pytest.exit(
            f"Refusing to run: TEST_DATABASE_URL points at '{database_name}'. The test run drops "
            "the whole public schema, so the database name must end with '_test'.",
            returncode=2,
        )

# Test configuration is forced (not defaulted) so a test run can never touch the dev database
# or depend on backend/.env. It must exist before the app and its settings are imported.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL if USE_POSTGRES else "sqlite:///./test_tmp.db"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-123456"
os.environ["PII_KEY"] = base64.b64encode(b"k" * 32).decode()
os.environ["HMAC_KEY"] = base64.b64encode(b"h" * 32).decode()
os.environ["AUDIT_HMAC_KEY"] = base64.b64encode(b"a" * 32).decode()

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_CLIENT_IP = "203.0.113.9"  # documentation address range (RFC 5737)


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


def pytest_collection_modifyitems(config, items):
    if USE_POSTGRES:
        return
    skip = pytest.mark.skip(reason="needs PostgreSQL: set TEST_DATABASE_URL")
    for item in items:
        if "postgres" in item.keywords:
            item.add_marker(skip)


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


@pytest.fixture(scope="session", autouse=True)
def _database_schema():
    """PostgreSQL: build the schema with the real Alembic migrations, once per test run."""
    if USE_POSTGRES:
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
        command.upgrade(alembic_config(), "head")
    yield


@pytest.fixture
def _tables():
    """Empty tables for every test."""
    if USE_POSTGRES:
        names = ", ".join(table.name for table in Base.metadata.sorted_tables)
        with engine.begin() as connection:
            # Replica mode switches triggers off for this transaction (superuser only), which is
            # the only way to clear the append-only tables between tests.
            connection.execute(text("SET LOCAL session_replication_role = replica"))
            connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))  # noqa: S608
    else:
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
