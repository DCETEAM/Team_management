import datetime
import json

from src import db


class LeavePolicy(db.Model):
    """Company-wide leave quota and working-week configuration (single active row)."""

    __tablename__ = "leave_policies"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    annual_leave_days = db.Column(db.Float, nullable=False, default=12.0)
    # JSON array of weekday ints: 0=Monday … 6=Sunday (Python weekday)
    working_weekdays = db.Column(db.Text, nullable=False, default="[0,1,2,3,4]")
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )

    def working_weekdays_list(self):
        try:
            data = json.loads(self.working_weekdays or "[]")
            return sorted({int(x) for x in data if 0 <= int(x) <= 6})
        except (TypeError, ValueError, json.JSONDecodeError):
            return [0, 1, 2, 3, 4]

    def set_working_weekdays(self, days):
        cleaned = sorted({int(d) for d in (days or []) if 0 <= int(d) <= 6})
        if not cleaned:
            cleaned = [0, 1, 2, 3, 4]
        self.working_weekdays = json.dumps(cleaned)

    @property
    def monthly_leave_days(self):
        return float(self.annual_leave_days) / 12.0

    def __repr__(self):
        return f"<LeavePolicy annual={self.annual_leave_days}>"