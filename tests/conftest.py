"""Shared fixtures: an isolated in-memory database per test.

Environment is set before importing the app so tests use a test secret
and a low bcrypt cost (hashing stays real, just faster).
"""

import os

os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["BCRYPT_ROUNDS"] = "4"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

USER_A = {"email": "alice@example.com", "password": "alice-password"}
USER_B = {"email": "bob@example.com", "password": "bob-password-1"}


@pytest.fixture()
def client():
    """TestClient backed by a fresh in-memory SQLite database."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # No `with` block: the lifespan hook (which creates tables in the
    # real tasks.db) is intentionally not run during tests.
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register_and_login(client: TestClient, credentials: dict) -> dict:
    """Register a user, log in, and return Authorization headers."""
    response = client.post("/auth/register", json=credentials)
    assert response.status_code == 201, response.text
    response = client.post("/auth/login", json=credentials)
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def auth_headers(client: TestClient) -> dict:
    """Authorization headers for the primary test user (Alice)."""
    return register_and_login(client, USER_A)


@pytest.fixture()
def other_headers(client: TestClient) -> dict:
    """Authorization headers for a second user (Bob)."""
    return register_and_login(client, USER_B)
