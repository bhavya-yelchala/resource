"""Draft replies and enforce owner approval. No AI, so no invented prices or slots."""
from dataclasses import dataclass

QUESTIONS = {"dates": "which date", "start": "what time", "people": "how many players"}


def clock(hour: int) -> str:
    return f"{hour % 12 or 12} {'am' if hour < 12 else 'pm'}"


def draft_reply(missing: list[str], slots: list[int], price: int) -> str:
    """`slots` holds free start hours, best first."""
    if missing:
        asked = " and ".join(QUESTIONS[field] for field in missing)
        return f"Hi! Could you tell me {asked}?"
    if not slots:
        return "Sorry, we have no free slot near that time. Would another day work?"
    times = ", ".join(clock(hour) for hour in slots)
    return f"Hi! We have these free: {times}. Price is Rs {price} per hour. Which one suits you?"


@dataclass
class Draft:
    text: str
    status: str = "pending"

    def approve(self, edited_text: str | None = None) -> None:
        self._require_pending()
        self.text = edited_text or self.text
        self.status = "approved"

    def reject(self) -> None:
        self._require_pending()
        self.status = "rejected"

    def sendable_text(self) -> str:
        if self.status != "approved":
            raise PermissionError("The owner has not approved this reply")
        return self.text

    def _require_pending(self) -> None:
        if self.status != "pending":
            raise ValueError(f"Draft is already {self.status}")
