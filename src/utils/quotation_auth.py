from functools import wraps

from flask import jsonify

from src.models.admin_model import Admin


def admin_position_for_user(role, role_id):
    """Return position string for admin-side users: superadmin | admin | scrum."""
    if role not in ("superadmin", "admin", "scrum") or not role_id:
        return None, False
    admin = Admin.query.get(role_id)
    if not admin:
        return None, False
    if admin.is_superadmin:
        return "superadmin", True
    if admin.is_scrum:
        return "scrum", False
    return "admin", False


def user_can_access_quotations(decoded_payload):
    role = (decoded_payload.get("role") or "").lower()
    if role == "superadmin":
        return True
    if role == "admin":
        _, is_super = admin_position_for_user(role, decoded_payload.get("role_id"))
        return is_super
    return False


def quotation_superadmin_required(f):
    @wraps(f)
    def decorated(decoded_payload, *args, **kwargs):
        if not user_can_access_quotations(decoded_payload):
            return (
                jsonify(
                    {
                        "status": 0,
                        "message": "Quotations are available only to Super Admin",
                    }
                ),
                403,
            )
        return f(decoded_payload, *args, **kwargs)

    return decorated