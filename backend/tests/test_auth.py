PASSWORD = "correct-horse-battery-staple"


def test_register_then_login_happy_path(client):
    payload = {"email": "alice@example.com", "password": PASSWORD}
    assert client.post("/auth/register", json=payload).status_code == 201
    response = client.post("/auth/login", json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "authenticated"
