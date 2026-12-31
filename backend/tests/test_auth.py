import pytest
from fastapi.testclient import TestClient

from app.auth import failures, hash_password, verify_password
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    failures.clear()
    monkeypatch.setenv("OWNER_PASSWORD_HASH", hash_password("test-password"))
    monkeypatch.setenv("JWT_SECRET", "a-test-secret-that-is-long-enough-123")


def login(password):
    return client.post("/auth/login", data={"username": "owner", "password": password})


def test_password_is_not_stored_as_text():
    stored = hash_password("test-password")
    assert "test-password" not in stored
    assert verify_password("test-password", stored)
    assert not verify_password("wrong", stored)


def test_login():
    assert login("test-password").status_code == 200
    assert login("wrong").status_code == 401


def test_enquiries_need_a_valid_token():
    assert client.get("/enquiries").status_code == 401
    bad = {"Authorization": "Bearer not-a-token"}
    assert client.get("/enquiries", headers=bad).status_code == 401


def test_blocks_after_five_wrong_passwords():
    for _ in range(5):
        assert login("wrong").status_code == 401
    assert login("test-password").status_code == 429
