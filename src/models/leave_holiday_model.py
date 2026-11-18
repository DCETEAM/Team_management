import datetime

from src import db


class LeaveHoliday(db.Model):
    """Festival / company holidays shown on the leave calendar."""

    __tablename__ = "leave_holidays"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    holiday_date = db.Column(db.Date, nullable=False, unique=True)
    name = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def __repr__(self):
        return f"<LeaveHoliday {self.holiday_date} {self.name}>"