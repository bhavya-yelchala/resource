from datetime import date

from app.sheets import BookingSheet

DAY = date(2027, 1, 3)


class FakeWorksheet:
    def __init__(self):
        self.rows = []

    def get_all_values(self):
        return [list(row) for row in self.rows]

    def append_row(self, row):
        self.rows.append(row)


def test_same_booking_is_written_once():
    fake = FakeWorksheet()
    sheet = BookingSheet(lambda: fake)
    sheet.add(DAY, 18, 1)
    sheet.add(DAY, 18, 1)
    assert fake.rows == [["date", "hour", "booking_id"], ["2027-01-03", "18", "1"]]


def test_reads_hand_typed_bookings():
    fake = FakeWorksheet()
    fake.rows = [["date", "hour"], ["2027-01-03", "19"], ["2027-01-04", "20"]]
    assert BookingSheet(lambda: fake).booked_hours(DAY) == {19}
