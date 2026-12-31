"""Enquiry endpoints: read, draft, approve, book."""
import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.chat_import import mask_phones
from app.extraction import extract, missing_fields
from app.models import Booking, EnquiryRecord, get_session
from app.replies import Draft, draft_reply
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


def booked_hours(session: Session, day: date) -> set[int]:
    return set(session.scalars(select(Booking.hour).where(Booking.day == day)))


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
           extractor=Depends(get_extractor)):
    message = mask_phones(body.message)  # mask before it leaves our server
    try:
        found = extractor(message, body.sent_on)
    except Exception:
        logger.exception("Extraction failed")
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
            ranked = best_slots(VENUE, booked_hours(session, day), hour,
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
def book(enquiry_id: int, body: BookingRequest, session: Session = Depends(get_session)):
    record = find(session, enquiry_id)
    if record.status != "approved":
        raise HTTPException(409, "Approve the reply first")
    if body.hour not in free_hours(VENUE, booked_hours(session, body.day)):
        raise HTTPException(409, "That slot is not available")
    session.add(Booking(enquiry_id=record.id, day=body.day, hour=body.hour))
    record.status = "booked"
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "That slot was just booked")
    return {"day": body.day, "hour": body.hour}
