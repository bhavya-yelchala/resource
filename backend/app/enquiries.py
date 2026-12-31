"""Enquiry endpoints: read, draft, approve, book."""
import logging
import time
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.chat_import import mask_phones, parse_chat
from app.extraction import PROMPT_VERSION, extract, last_usage, missing_fields
from app.models import AiCall, Booking, EnquiryRecord, get_session
from app.replies import Draft, draft_reply
from app.sheets import get_sheet
from app.slots import Venue, best_slots, free_hours

router = APIRouter(prefix="/enquiries", tags=["enquiries"])
logger = logging.getLogger("enquiries")

# Demo values. Replace with the real venue's details.
VENUE = Venue(name="Demo Turf", capacity=14, price_per_hour=1000)


def get_extractor():
    return extract


class NewEnquiry(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    sent_on: date


class Approval(BaseModel):
    text: str | None = Field(default=None, max_length=1000)


class BookingRequest(BaseModel):
    day: date
    hour: int


def to_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:  # never trust the model's format
        return None


def to_hour(value: str | None) -> int | None:
    try:
        hour = int(value.split(":")[0])
    except (AttributeError, ValueError):
        return None
    return hour if 0 <= hour <= 23 else None


def booked_hours(session: Session, day: date, sheet=None) -> set[int]:
    hours = set(session.scalars(select(Booking.hour).where(Booking.day == day)))
    if sheet:
        try:
            hours |= sheet.booked_hours(day)
        except Exception as error:  # fall back to our database
            logger.error("Sheet read failed: %s", type(error).__name__)
    return hours


def save_to_sheet(sheet, booking: Booking) -> str:
    if not sheet:
        return "off"
    try:
        sheet.add(booking.day, booking.hour, booking.id)
    except Exception as error:  # the booking is already safe in the database
        logger.error("Sheet write failed: %s", type(error).__name__)
        return "not saved"
    return "saved"


def as_dict(record: EnquiryRecord) -> dict:
    return {
        "id": record.id,
        "message": record.message,
        "intent": record.intent,
        "wanted_date": record.wanted_date,
        "reply": record.reply,
        "status": record.status,
    }


def find(session: Session, enquiry_id: int) -> EnquiryRecord:
    record = session.get(EnquiryRecord, enquiry_id)
    if record is None:
        raise HTTPException(404, "Enquiry not found")
    return record


@router.post("", status_code=201)
def create(body: NewEnquiry, session: Session = Depends(get_session),
           extractor=Depends(get_extractor), sheet=Depends(get_sheet)):
    message = mask_phones(body.message)  # mask before it leaves our server
    found, failure = None, None
    last_usage.set((None, None))
    started = time.perf_counter()
    try:
        found = extractor(message, body.sent_on)
    except Exception as error:
        failure = type(error).__name__
        logger.error("Extraction failed: %s", failure)  # no message text in logs
    tokens_in, tokens_out = last_usage.get()
    session.add(AiCall(prompt_version=PROMPT_VERSION, ok=failure is None,
                       seconds=time.perf_counter() - started, input_tokens=tokens_in,
                       output_tokens=tokens_out, error_type=failure))
    session.commit()
    if failure:
        raise HTTPException(502, "Could not read the message. Try again.")

    day = to_date(found.dates[0]) if found.dates else None
    reply = ""  # cancel, price and other: the owner writes the reply
    if found.intent == "booking":
        hour = to_hour(found.start)
        missing = missing_fields(found)
        if day is None and "dates" not in missing:
            missing.append("dates")
        if hour is None and "start" not in missing:
            missing.append("start")
        if missing:
            reply = draft_reply(missing, [], VENUE.price_per_hour)
        elif found.people > VENUE.capacity:
            reply = f"Sorry, we can host up to {VENUE.capacity} players."
        else:
            ranked = best_slots(VENUE, booked_hours(session, day, sheet), hour,
                                found.people, found.budget)
            reply = draft_reply([], [h for h, _ in ranked], VENUE.price_per_hour)

    record = EnquiryRecord(message=message, intent=found.intent,
                           wanted_date=day, reply=reply)
    session.add(record)
    session.commit()
    return as_dict(record)


@router.get("")
def list_all(session: Session = Depends(get_session)):
    query = select(EnquiryRecord).order_by(EnquiryRecord.id.desc())
    return [as_dict(record) for record in session.scalars(query)]


@router.get("/stats")
def stats(session: Session = Depends(get_session)):
    calls, seconds, tokens_in, tokens_out = session.execute(select(
        func.count(AiCall.id), func.avg(AiCall.seconds),
        func.sum(AiCall.input_tokens), func.sum(AiCall.output_tokens))).one()
    failed = session.scalar(select(func.count(AiCall.id)).where(AiCall.ok.is_(False)))
    return {"calls": calls, "failed": failed, "average_seconds": round(seconds or 0, 2),
            "input_tokens": tokens_in or 0, "output_tokens": tokens_out or 0}


@router.post("/sync")
def sync(session: Session = Depends(get_session), sheet=Depends(get_sheet)):
    """Retry bookings that did not reach the Sheet."""
    results = [save_to_sheet(sheet, b) for b in session.scalars(select(Booking))]
    return {result: results.count(result) for result in set(results)}


MAX_IMPORT = 10  # each message is one AI call


@router.post("/import")
def import_chat(file: UploadFile, session: Session = Depends(get_session),
                extractor=Depends(get_extractor), sheet=Depends(get_sheet)):
    raw = file.file.read(200_001)
    if len(raw) > 200_000:
        raise HTTPException(413, "File is too large")
    try:
        messages = parse_chat(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(422, "This is not a WhatsApp text export")

    # Skip the owner's own replies and anything already in the inbox.
    seen = set(session.scalars(select(EnquiryRecord.message)))
    fresh = []
    for item in messages:
        text = item.text[:1000]
        if item.sender != "Owner" and text.strip() and text not in seen:
            seen.add(text)
            fresh.append((text, item.sent_at.date()))

    added = failed = 0
    for text, sent_on in fresh[-MAX_IMPORT:]:  # newest messages
        try:
            create(NewEnquiry(message=text, sent_on=sent_on), session, extractor, sheet)
            added += 1
        except HTTPException:
            failed += 1
    return {"added": added, "failed": failed, "left": max(0, len(fresh) - MAX_IMPORT)}


def decide(session: Session, enquiry_id: int, approve: bool, text: str | None = None):
    record = find(session, enquiry_id)
    draft = Draft(record.reply, record.status)
    if approve and not (text or record.reply).strip():
        raise HTTPException(422, "Write a reply before approving")
    try:
        draft.approve(text) if approve else draft.reject()
    except ValueError as error:
        raise HTTPException(409, str(error))
    record.reply, record.status = draft.text, draft.status
    session.commit()
    return as_dict(record)


@router.post("/{enquiry_id}/approve")
def approve(enquiry_id: int, body: Approval, session: Session = Depends(get_session)):
    return decide(session, enquiry_id, True, body.text)


@router.post("/{enquiry_id}/reject")
def reject(enquiry_id: int, session: Session = Depends(get_session)):
    return decide(session, enquiry_id, False)


@router.post("/{enquiry_id}/book", status_code=201)
def book(enquiry_id: int, body: BookingRequest, session: Session = Depends(get_session),
         sheet=Depends(get_sheet)):
    record = find(session, enquiry_id)
    if record.status != "approved":
        raise HTTPException(409, "Approve the reply first")
    if body.hour not in free_hours(VENUE, booked_hours(session, body.day, sheet)):
        raise HTTPException(409, "That slot is not available")
    booking = Booking(enquiry_id=record.id, day=body.day, hour=body.hour)
    session.add(booking)
    record.status = "booked"
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "That slot was just booked")
    return {"day": body.day, "hour": body.hour, "sheet": save_to_sheet(sheet, booking)}
