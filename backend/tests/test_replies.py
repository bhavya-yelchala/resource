import pytest

from app.replies import Draft, clock, draft_reply


def test_asks_for_missing_details():
    assert draft_reply(["start", "people"], [], 1000) == (
        "Hi! Could you tell me what time and how many players?"
    )


def test_lists_free_slots_with_price():
    reply = draft_reply([], [18, 19], 1000)
    assert "6 pm, 7 pm" in reply and "Rs 1000" in reply


def test_no_slots():
    assert "no free slot" in draft_reply([], [], 1000)


def test_noon_and_midnight():
    assert (clock(0), clock(12)) == ("12 am", "12 pm")


def test_cannot_send_without_approval():
    with pytest.raises(PermissionError):
        Draft("hello").sendable_text()


def test_owner_can_edit_and_approve():
    draft = Draft("hello")
    draft.approve("hello there")
    assert draft.sendable_text() == "hello there"


def test_rejected_draft_stays_rejected():
    draft = Draft("hello")
    draft.reject()
    with pytest.raises(ValueError):
        draft.approve()
