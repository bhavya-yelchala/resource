"""Google Sheets link. Columns: date (YYYY-MM-DD), hour (0-23), booking_id."""
import os
from datetime import date
from functools import cached_property
from pathlib import Path

import gspread

from app.retry import with_retries

ROOT = Path(__file__).resolve().parents[2]
HEADER = ["date", "hour", "booking_id"]


def open_worksheet():
    key_file = ROOT / os.environ["GOOGLE_CREDENTIALS_FILE"]
    client = gspread.service_account(filename=key_file)
    client.set_timeout(15)
    return client.open_by_key(os.environ["SHEET_ID"]).sheet1


class BookingSheet:
    def __init__(self, opener=open_worksheet):
        self._opener = opener

    @cached_property
    def worksheet(self):
        return with_retries(self._opener, base_delay=1)

    def rows(self) -> list[list[str]]:
        return with_retries(lambda: self.worksheet.get_all_values(), base_delay=1)

    def booked_hours(self, day: date) -> set[int]:
        """Includes bookings the owner typed into the Sheet by hand."""
        wanted = day.isoformat()
        return {int(row[1]) for row in self.rows()
                if len(row) > 1 and row[0].strip() == wanted and row[1].strip().isdigit()}

    def add(self, day: date, hour: int, booking_id: int) -> None:
        """Safe to repeat: a booking already in the Sheet is not added again."""
        def attempt():
            rows = self.worksheet.get_all_values()
            if not rows:
                self.worksheet.append_row(HEADER)
            if any(len(row) > 2 and row[2] == str(booking_id) for row in rows):
                return
            self.worksheet.append_row([day.isoformat(), str(hour), str(booking_id)])

        with_retries(attempt, base_delay=1)


def get_sheet() -> BookingSheet | None:
    """None when Sheets is not configured, so the app still works without it."""
    if os.getenv("SHEET_ID") and os.getenv("GOOGLE_CREDENTIALS_FILE"):
        return BookingSheet()
    return None
