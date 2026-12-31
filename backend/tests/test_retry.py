import pytest

from app.retry import with_retries


class ApiError(Exception):
    def __init__(self, code):
        self.code = code


def failing(codes):
    queue = list(codes)

    def call():
        if queue:
            raise ApiError(queue.pop(0))
        return "ok"

    return call


def test_recovers_from_temporary_errors():
    waits = []
    assert with_retries(failing([503, 429]), sleep=waits.append) == "ok"
    assert waits == [5.0, 10.0]


def test_gives_up_after_last_attempt():
    with pytest.raises(ApiError):
        with_retries(failing([503] * 4), sleep=lambda _: None)


def test_does_not_retry_bad_requests():
    waits = []
    with pytest.raises(ApiError):
        with_retries(failing([400]), sleep=waits.append)
    assert waits == []
