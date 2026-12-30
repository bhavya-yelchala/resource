"""Read a WhatsApp chat export and hide phone numbers."""
import re
from dataclasses import dataclass
from datetime import datetime

# Android: "30/12/26, 8:15 pm - Name: text"
# iPhone:  "[30/12/26, 8:15:02 PM] Name: text"
HEADER = re.compile(
    r"^\[?(?P<date>\d{1,2}/\d{1,2}/\d{2,4}), "
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?(?:\s?[apAP]\.?[mM]\.?)?)"
    r"(?:\]| -) (?P<rest>.*)$"
)
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")


@dataclass
class Message:
    sent_at: datetime
    sender: str
    text: str


def mask_phones(text: str) -> str:
    return PHONE.sub("[phone]", text)


def parse_when(day: str, clock: str) -> datetime:
    clock = clock.replace(".", "").replace(" ", "").upper()
    year = "%y" if len(day.split("/")[-1]) == 2 else "%Y"
    seconds = ":%S" if clock.count(":") == 2 else ""
    hours = f"%I:%M{seconds}%p" if clock.endswith("M") else f"%H:%M{seconds}"
    return datetime.strptime(f"{day} {clock}", f"%d/%m/{year} {hours}")


def parse_chat(content: str) -> list[Message]:
    messages: list[Message] = []
    keep = False  # whether continuation lines belong to the last message
    for line in content.splitlines():
        # iPhone exports contain invisible characters.
        line = line.replace("\u200e", "").replace("\u202f", " ").replace("\ufeff", "")
        match = HEADER.match(line)
        if not match:
            if keep:
                messages[-1].text += "\n" + mask_phones(line)
            continue
        sender, colon, text = match["rest"].partition(": ")
        keep = bool(colon)  # lines without "Name: " are system notices
        if keep:
            messages.append(Message(
                sent_at=parse_when(match["date"], match["time"]),
                sender=mask_phones(sender),
                text=mask_phones(text),
            ))
    return messages
