import calendar
import datetime
import json
from collections import defaultdict

from sqlalchemy import extract

from src import db
from src.models.leave_holiday_model import LeaveHoliday
from src.models.leave_policy_model import LeavePolicy
from src.models.leave_request_model import LeaveRequest

QUOTA_STATUSES = ("approved", "pending")


def get_or_create_policy():
    row = LeavePolicy.query.order_by(LeavePolicy.id.asc()).first()
    if not row:
        row = LeavePolicy(annual_leave_days=12.0)
        row.set_working_weekdays([0, 1, 2, 3, 4])
        db.session.add(row)
        db.session.commit()
    return row


def policy_payload(policy):
    days = policy.working_weekdays_list()
    return {
        "id": policy.id,
        "annual_leave_days": float(policy.annual_leave_days),
        "monthly_leave_days": round(policy.monthly_leave_days, 2),
        "working_weekdays": days,
    }


def is_working_day(day, working_weekdays):
    return day.weekday() in working_weekdays


def is_weekend(day, working_weekdays):
    return not is_working_day(day, working_weekdays)


def iter_dates(start, end):
    d = start
    while d <= end:
        yield d
        d += datetime.timedelta(days=1)


def leave_category(leave):
    cat = getattr(leave, "leave_category", None) or "normal"
    return str(cat).lower()


def counts_toward_quota(leave):
    if leave.type == "permission":
        return False
    if leave.status not in QUOTA_STATUSES:
        return False
    if leave_category(leave) == "religious":
        return False
    return True


def units_for_leave(leave, working_weekdays):
    if not counts_toward_quota(leave):
        return 0.0
    per_day = 0.5 if leave.leave_subtype == "half_day" else 1.0
    total = 0.0
    for d in iter_dates(leave.start_date, leave.end_date):
        if is_working_day(d, working_weekdays):
            total += per_day
    return total


def religious_days_for_leave(leave, working_weekdays):
    if leave.type != "leave" or leave_category(leave) != "religious":
        return 0.0
    if leave.status not in QUOTA_STATUSES:
        return 0.0
    per_day = 0.5 if leave.leave_subtype == "half_day" else 1.0
    total = 0.0
    for d in iter_dates(leave.start_date, leave.end_date):
        if is_working_day(d, working_weekdays):
            total += per_day
    return total


def user_leaves(role_id, role):
    return LeaveRequest.query.filter_by(role_id=role_id, role=role).all()


def usage_summary(role_id, role, year, policy=None):
    policy = policy or get_or_create_policy()
    weekdays = policy.working_weekdays_list()
    leaves = user_leaves(role_id, role)

    annual_used = 0.0
    religious_used = 0.0

    for lv in leaves:
        for d in iter_dates(lv.start_date, lv.end_date):
            if d.year != year:
                continue
            if lv.type == "leave" and lv.status in QUOTA_STATUSES:
                per = 0.5 if lv.leave_subtype == "half_day" else 1.0
                if not is_working_day(d, weekdays):
                    continue
                if leave_category(lv) == "religious":
                    religious_used += per
                elif counts_toward_quota(lv):
                    annual_used += per

    return {
        "annual_used": round(annual_used, 2),
        "annual_remaining": round(max(0, float(policy.annual_leave_days) - annual_used), 2),
        "religious_days_used": round(religious_used, 2),
        "monthly_limit": round(policy.monthly_leave_days, 2),
    }


def usage_for_month(role_id, role, year, month, policy=None):
    policy = policy or get_or_create_policy()
    weekdays = policy.working_weekdays_list()
    leaves = user_leaves(role_id, role)
    month_used = 0.0
    for lv in leaves:
        if not counts_toward_quota(lv):
            continue
        for d in iter_dates(lv.start_date, lv.end_date):
            if d.year == year and d.month == month and is_working_day(d, weekdays):
                month_used += 0.5 if lv.leave_subtype == "half_day" else 1.0
    return round(month_used, 2)


def projected_units(leave_type, leave_subtype, leave_category_val, start, end, working_weekdays):
    if leave_type == "permission":
        return 0.0
    if (leave_category_val or "normal").lower() == "religious":
        return 0.0
    per_day = 0.5 if leave_subtype == "half_day" else 1.0
    total = 0.0
    for d in iter_dates(start, end):
        if is_working_day(d, working_weekdays):
            total += per_day
    return total


def collect_leave_quota_warnings(
    role_id, role, leave_type, leave_subtype, leave_category_val, start, end, exclude_leave_id=None
):
    """Non-blocking policy notices (submission still allowed)."""
    warnings = []
    policy = get_or_create_policy()
    weekdays = policy.working_weekdays_list()
    projected = projected_units(leave_type, leave_subtype, leave_category_val, start, end, weekdays)
    if projected <= 0:
        return warnings

    year = start.year
    leaves = user_leaves(role_id, role)
    annual_used = 0.0

    for lv in leaves:
        if exclude_leave_id and lv.id == exclude_leave_id:
            continue
        for d in iter_dates(lv.start_date, lv.end_date):
            if d.year != year:
                continue
            if not counts_toward_quota(lv):
                continue
            if is_working_day(d, weekdays):
                annual_used += 0.5 if lv.leave_subtype == "half_day" else 1.0

    if annual_used + projected > float(policy.annual_leave_days) + 1e-6:
        warnings.append(
            f"Annual allowance: policy is {policy.annual_leave_days} days/year; "
            f"you have used {annual_used:.1f} and this request adds {projected:.1f} more."
        )

    months_touched = {(d.year, d.month) for d in iter_dates(start, end) if is_working_day(d, weekdays)}
    per_day = 0.5 if leave_subtype == "half_day" else 1.0
    for y, m in months_touched:
        month_used = usage_for_month(role_id, role, y, m, policy)
        proj_month = 0.0
        for d in iter_dates(start, end):
            if d.year == y and d.month == m and is_working_day(d, weekdays):
                proj_month += per_day
        if month_used + proj_month > policy.monthly_leave_days + 1e-6:
            warnings.append(
                f"Monthly guidance: about {policy.monthly_leave_days:.2f} day(s)/month; "
                f"in {calendar.month_name[m]} {y} you have used {month_used:.1f} "
                f"and this request adds {proj_month:.1f} more."
            )
    return warnings


def validate_leave_quota(role_id, role, leave_type, leave_subtype, leave_category_val, start, end, exclude_leave_id=None):
    """Deprecated alias — quotas warn only; use collect_leave_quota_warnings."""
    return collect_leave_quota_warnings(
        role_id, role, leave_type, leave_subtype, leave_category_val, start, end, exclude_leave_id
    )


def holidays_for_year(year):
    rows = (
        LeaveHoliday.query.filter(extract("year", LeaveHoliday.holiday_date) == year)
        .order_by(LeaveHoliday.holiday_date)
        .all()
    )
    return [{"id": h.id, "date": h.holiday_date.isoformat(), "name": h.name} for h in rows]


def calendar_day_markers(role_id, role, year, month, policy=None):
    policy = policy or get_or_create_policy()
    weekdays = policy.working_weekdays_list()
    leaves = user_leaves(role_id, role)
    holiday_map = {h.holiday_date: h.name for h in LeaveHoliday.query.all()}

    markers = {}
    for lv in leaves:
        if lv.status in ("rejected", "cancelled"):
            continue
        for d in iter_dates(lv.start_date, lv.end_date):
            if d.year != year or d.month != month:
                continue
            key = d.isoformat()
            if lv.type == "permission":
                markers[key] = {**markers.get(key, {}), "kind": "permission", "leave_id": lv.id}
            elif leave_category(lv) == "religious":
                markers[key] = {**markers.get(key, {}), "kind": "religious", "leave_id": lv.id}
            elif lv.leave_subtype == "half_day":
                markers[key] = {**markers.get(key, {}), "kind": "half_leave", "leave_id": lv.id}
            else:
                markers[key] = {**markers.get(key, {}), "kind": "leave_full", "leave_id": lv.id}

    days_in_month = calendar.monthrange(year, month)[1]
    calendar_days = []
    for day_num in range(1, days_in_month + 1):
        d = datetime.date(year, month, day_num)
        iso = d.isoformat()
        entry = {"date": iso, "weekday": d.weekday()}
        if is_weekend(d, weekdays):
            entry["kind"] = "weekend"
        if iso in markers:
            entry.update(markers[iso])
        if d in holiday_map:
            entry["holiday_name"] = holiday_map[d]
            if "kind" not in entry or entry.get("kind") == "weekend":
                entry["kind"] = "holiday"
        calendar_days.append(entry)

    return calendar_days


def build_dashboard(role_id, role, year=None, month=None):
    today = datetime.date.today()
    year = int(year or today.year)
    month = int(month or today.month)
    policy = get_or_create_policy()
    pol = policy_payload(policy)
    usage = usage_summary(role_id, role, year, policy)
    usage["month_used"] = usage_for_month(role_id, role, year, month, policy)
    usage["month_remaining"] = round(max(0, pol["monthly_leave_days"] - usage["month_used"]), 2)

    return {
        "year": year,
        "month": month,
        "policy": pol,
        "usage": usage,
        "holidays": holidays_for_year(year),
        "calendar_days": calendar_day_markers(role_id, role, year, month, policy),
    }