from datetime import date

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


def get_session():
    with Session(engine) as session:
        yield session
