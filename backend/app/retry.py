"""Retry calls that fail for temporary reasons."""
import time

TEMPORARY = {429, 500, 503}


def with_retries(call, attempts: int = 4, base_delay: float = 5.0, sleep=time.sleep):
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as error:
            temporary = getattr(error, "code", None) in TEMPORARY
            if not temporary or attempt == attempts:
                raise
            sleep(base_delay * 2 ** (attempt - 1))  # 5, 10, 20 seconds
