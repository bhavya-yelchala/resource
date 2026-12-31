from datetime import date, datetime, timezone

from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.database import engine


class Base(DeclarativeBase):
    pass


class EnquiryRecord(Base):
    __tablename__ = "enquiries"

    id: Mapped[int] = mapped_column(primary_key=True)
    message: Mapped[str] = mapped_column(Text)  # phone numbers already masked
    intent: Mapped[str] = mapped_column(String(10))
    wanted_date: Mapped[date | None]
    reply: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(10), default="pending")


class Booking(Base):
    __tablename__ = "bookings"
    # The database itself refuses a double booking.
    __table_args__ = (UniqueConstraint("day", "hour"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_id: Mapped[int]
    day: Mapped[date]
    hour: Mapped[int]


class AiCall(Base):
    """One row per AI call. Holds numbers only, never the message."""
    __tablename__ = "ai_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    prompt_version: Mapped[str] = mapped_column(String(10))
    ok: Mapped[bool]
    seconds: Mapped[float]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    error_type: Mapped[str | None] = mapped_column(String(100))


def get_session():
    with Session(engine) as session:
        yield session
