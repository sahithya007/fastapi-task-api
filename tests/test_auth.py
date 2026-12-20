"""Tests for registration, login, and token-protected endpoints."""

from tests.conftest import USER_A


def test_health_check(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_creates_user_without_exposing_password(client):
    response = client.post("/auth/register", json=USER_A)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == USER_A["email"]
    assert isinstance(body["id"], int)
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_duplicate_email_returns_409(client):
    assert client.post("/auth/register", json=USER_A).status_code == 201
    response = client.post("/auth/register", json=USER_A)
    assert response.status_code == 409


def test_register_email_is_case_insensitive(client):
    assert client.post("/auth/register", json=USER_A).status_code == 201
    duplicate = {"email": "ALICE@example.com", "password": "another-password"}
    assert client.post("/auth/register", json=duplicate).status_code == 409
    # ...and login works with any casing.
    login = {"email": "Alice@Example.com", "password": USER_A["password"]}
    assert client.post("/auth/login", json=login).status_code == 200


def test_register_invalid_email_returns_422(client):
    response = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "long-enough"},
    )
    assert response.status_code == 422


def test_register_short_password_returns_422(client):
    response = client.post(
        "/auth/register",
        json={"email": "short@example.com", "password": "short"},
    )
    assert response.status_code == 422


def test_login_returns_bearer_token(client):
    client.post("/auth/register", json=USER_A)
    response = client.post("/auth/login", json=USER_A)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_wrong_password_returns_401(client):
    client.post("/auth/register", json=USER_A)
    response = client.post(
        "/auth/login",
        json={"email": USER_A["email"], "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_login_unknown_email_returns_401(client):
    response = client.post(
        "/auth/login",
        json={"email": "ghost@example.com", "password": "whatever-123"},
    )
    assert response.status_code == 401


def test_me_returns_current_user(client, auth_headers):
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == USER_A["email"]


def test_me_without_token_returns_401(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_invalid_token_returns_401(client):
    headers = {"Authorization": "Bearer not-a-real-token"}
    assert client.get("/auth/me", headers=headers).status_code == 401
