from datetime import datetime

from app.chat_import import mask_phones, parse_chat


def test_android_line():
    [m] = parse_chat("30/12/26, 8:15 pm - Customer A: kal 7pm slot?")
    assert m.sent_at == datetime(2026, 12, 30, 20, 15)
    assert (m.sender, m.text) == ("Customer A", "kal 7pm slot?")


def test_iphone_line():
    [m] = parse_chat("[30/12/2026, 8:15:02\u202fPM] Customer A: hi")
    assert m.sent_at == datetime(2026, 12, 30, 20, 15, 2)


def test_multi_line_message():
    [m] = parse_chat("30/12/26, 20:15 - A: hello\nslot tomorrow?")
    assert m.text == "hello\nslot tomorrow?"


def test_system_notice_is_skipped():
    assert parse_chat("30/12/26, 8:15 pm - Messages are end-to-end encrypted") == []


def test_phone_numbers_are_masked():
    assert mask_phones("call +91 98765 43210 or 9876543210") == "call [phone] or [phone]"
    [m] = parse_chat("30/12/26, 8:15 pm - +91 98765 43210: hi")
    assert m.sender == "[phone]"
