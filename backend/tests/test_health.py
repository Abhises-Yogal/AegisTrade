from app.config import settings


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_security_headers_are_set(client):
    headers = client.get("/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store"


def test_settings_defaults():
    assert settings.access_ttl_min == 15
    assert settings.refresh_ttl_days == 7
    assert settings.max_failed_attempts == 5
