import datetime

from flask import jsonify, request

from src import db
from src.models.leave_holiday_model import LeaveHoliday
from src.models.leave_policy_model import LeavePolicy
from src.services.leave_quota_service import (
    build_dashboard,
    get_or_create_policy,
    holidays_for_year,
    policy_payload,
)

POLICY_ADMIN_ROLES = ("superadmin", "admin", "scrum")


def _policy_admin(role):
    return role in POLICY_ADMIN_ROLES


def get_leave_policy(decoded_payload):
    try:
        policy = get_or_create_policy()
        return jsonify({"status": 1, "policy": policy_payload(policy)}), 200
    except Exception as e:
        return jsonify({"status": 0, "error": str(e)}), 500


def update_leave_policy(decoded_payload):
    if not _policy_admin(decoded_payload.get("role")):
        return jsonify({"msg": "Not allowed", "status": 0}), 403
    try:
        data = request.get_json() or {}
        policy = get_or_create_policy()
        if "annual_leave_days" in data:
            try:
                val = float(data["annual_leave_days"])
                if val < 0:
                    return jsonify({"msg": "Annual leave days must be 0 or more", "status": 0}), 400
                policy.annual_leave_days = val
            except (TypeError, ValueError):
                return jsonify({"msg": "Invalid annual leave days", "status": 0}), 400
        if "working_weekdays" in data:
            policy.set_working_weekdays(data["working_weekdays"])
        db.session.commit()
        return jsonify({"msg": "Leave policy updated", "status": 1, "policy": policy_payload(policy)}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": 0, "error": str(e)}), 500


def list_leave_holidays(decoded_payload):
    try:
        year = request.args.get("year")
        if year:
            try:
                year = int(year)
            except ValueError:
                year = datetime.date.today().year
            items = holidays_for_year(year)
        else:
            rows = LeaveHoliday.query.order_by(LeaveHoliday.holiday_date.asc()).all()
            items = [
                {"id": h.id, "date": h.holiday_date.isoformat(), "name": h.name}
                for h in rows
            ]
        return jsonify({"status": 1, "holidays": items}), 200
    except Exception as e:
        return jsonify({"status": 0, "error": str(e)}), 500


def create_leave_holiday(decoded_payload):
    if not _policy_admin(decoded_payload.get("role")):
        return jsonify({"msg": "Not allowed", "status": 0}), 403
    try:
        data = request.get_json() or {}
        date_str = data.get("date") or data.get("holiday_date")
        name = (data.get("name") or "").strip()
        if not date_str or not name:
            return jsonify({"msg": "Date and name are required", "status": 0}), 400
        try:
            holiday_date = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"msg": "Invalid date format (YYYY-MM-DD)", "status": 0}), 400
        if LeaveHoliday.query.filter_by(holiday_date=holiday_date).first():
            return jsonify({"msg": "Holiday already exists for this date", "status": 0}), 400
        row = LeaveHoliday(holiday_date=holiday_date, name=name)
        db.session.add(row)
        db.session.commit()
        return jsonify(
            {
                "status": 1,
                "holiday": {"id": row.id, "date": row.holiday_date.isoformat(), "name": row.name},
            }
        ), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": 0, "error": str(e)}), 500


def delete_leave_holiday(decoded_payload, holiday_id):
    if not _policy_admin(decoded_payload.get("role")):
        return jsonify({"msg": "Not allowed", "status": 0}), 403
    try:
        row = LeaveHoliday.query.get(holiday_id)
        if not row:
            return jsonify({"msg": "Holiday not found", "status": 0}), 404
        db.session.delete(row)
        db.session.commit()
        return jsonify({"msg": "Holiday deleted", "status": 1}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": 0, "error": str(e)}), 500


def get_leave_dashboard(decoded_payload):
    try:
        role_id = decoded_payload.get("role_id")
        role = decoded_payload.get("role")
        year = request.args.get("year")
        month = request.args.get("month")
        data = build_dashboard(role_id, role, year, month)
        return jsonify({"status": 1, **data}), 200
    except Exception as e:
        return jsonify({"status": 0, "error": str(e)}), 500