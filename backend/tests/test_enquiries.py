import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth import require_owner
from app.enquiries import get_extractor
from app.extraction import Enquiry
from app.main import app
from app.models import Base, get_session
from app.sheets import get_sheet


def fake_extractor(message, sent_on):
    """Stands in for the AI, so tests are free and repeatable."""
    return Enquiry(intent="booking", dates=["2027-01-03"], start="18:00",
                   end=None, people=10, budget=None)


@pytest.fixture
def client():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)

    def session():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_extractor] = lambda: fake_extractor
    app.dependency_overrides[require_owner] = lambda: "owner"
    app.dependency_overrides[get_sheet] = lambda: None  # never touch a real Sheet
    yield TestClient(app)
    app.dependency_overrides.clear()


def create(client, message="Sunday 6pm, 10 players"):
    return client.post("/enquiries", json={"message": message, "sent_on": "2026-12-31"}).json()


def test_drafts_a_reply_and_masks_phone(client):
    body = create(client, "Sunday 6pm, call 9876543210")
    assert body["status"] == "pending"
    assert "6 pm" in body["reply"]
    assert "9876543210" not in body["message"]


def test_cannot_book_before_approval(client):
    number = create(client)["id"]
    response = client.post(f"/enquiries/{number}/book", json={"day": "2027-01-03", "hour": 18})
    assert response.status_code == 409


def test_approve_then_book_blocks_the_slot(client):
    slot = {"day": "2027-01-03", "hour": 18}
    first, second = create(client)["id"], create(client)["id"]
    for number in (first, second):
        assert client.post(f"/enquiries/{number}/approve", json={}).status_code == 200
    assert client.post(f"/enquiries/{first}/book", json=slot).status_code == 201
    assert client.post(f"/enquiries/{second}/book", json=slot).status_code == 409
    assert "6 pm" not in create(client)["reply"]


def test_cannot_decide_twice(client):
    number = create(client)["id"]
    client.post(f"/enquiries/{number}/reject")
    assert client.post(f"/enquiries/{number}/approve", json={}).status_code == 409


def test_import_skips_owner_and_repeats(client):
    chat = (b"30/12/26, 9:02 am - Customer A: Sunday 6pm, 10 players\n"
            b"30/12/26, 9:05 am - Owner: checking\n")
    files = {"file": ("chat.txt", chat, "text/plain")}
    assert client.post("/enquiries/import", files=files).json()["added"] == 1
    assert client.post("/enquiries/import", files=files).json()["added"] == 0


def test_ai_calls_are_counted_including_failures(client):
    create(client)

    def broken(message, sent_on):
        raise TimeoutError

    app.dependency_overrides[get_extractor] = lambda: broken
    response = client.post("/enquiries", json={"message": "hi", "sent_on": "2026-12-31"})
    assert response.status_code == 502
    stats = client.get("/enquiries/stats").json()
    assert (stats["calls"], stats["failed"]) == (2, 1)
