# tests/test_api_auth.py
from app.core.security import decode_token


def test_register_and_login(client):
    # Register
    r = client.post("/api/auth/register", params={"email": "testuser@example.com", "password": "pass123!"})
    assert r.status_code == 200, r.text
    user_id = r.json()["id"]

    # Login
    r2 = client.post("/api/auth/token", data={"username": "testuser@example.com", "password": "pass123!"})
    assert r2.status_code == 200, r2.text
    token = r2.json()["access_token"]
    assert token

    # Decode token -> subject should be user id string
    sub = decode_token(token)
    assert sub is not None and int(sub) == int(user_id)

    # Me endpoint using Authorization header
    r3 = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert r3.status_code == 200
    assert r3.json()["email"] == "testuser@example.com"
    