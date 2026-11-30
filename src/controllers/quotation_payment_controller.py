import datetime
from decimal import Decimal
from flask import jsonify, request
from src import db
from src.models.quotation_model import Quotation, QuotationPayment, PaymentAuditLog
from src.services.document_number_service import next_document_number
from src.services.quotation_financial_service import (
    compute_quotation_financials,
    payment_snapshot_for_create,
    total_paid,
)
from src.utils.date_utils import parse_date, safe_isoformat


def _payment_to_dict(payment, include_audit=False):
    data = {
        "id": payment.id,
        "quotation_id": payment.quotation_id,
        "receipt_number": payment.receipt_number,
        "payment_date": safe_isoformat(payment.payment_date),
        "amount": float(payment.amount),
        "payment_method": payment.payment_method,
        "transaction_reference": payment.transaction_reference,
        "description": payment.description,
        "notes": payment.notes,
        "snapshot_total_project_amount": float(payment.snapshot_total_project_amount)
        if payment.snapshot_total_project_amount is not None
        else None,
        "snapshot_total_paid_before": float(payment.snapshot_total_paid_before)
        if payment.snapshot_total_paid_before is not None
        else None,
        "snapshot_total_paid_after": float(payment.snapshot_total_paid_after)
        if payment.snapshot_total_paid_after is not None
        else None,
        "snapshot_balance_after": float(payment.snapshot_balance_after)
        if payment.snapshot_balance_after is not None
        else None,
        "created_at": safe_isoformat(payment.created_at),
        "updated_at": safe_isoformat(payment.updated_at),
    }
    if include_audit:
        data["audit_logs"] = [
            {
                "id": log.id,
                "action": log.action,
                "before_data": log.before_data,
                "after_data": log.after_data,
                "edited_by_user_id": log.edited_by_user_id,
                "edited_by_role": log.edited_by_role,
                "reason": log.reason,
                "created_at": safe_isoformat(log.created_at),
            }
            for log in payment.audit_logs
        ]
    return data


def _audit(payment, quotation_id, action, before, after, decoded_payload, reason=None):
    db.session.add(
        PaymentAuditLog(
            payment_id=payment.id if payment else None,
            quotation_id=quotation_id,
            action=action,
            before_data=before,
            after_data=after,
            edited_by_user_id=decoded_payload.get("user_id") if decoded_payload else None,
            edited_by_role=decoded_payload.get("role") if decoded_payload else None,
            reason=reason,
        )
    )


def list_quotation_payments(decoded_payload, quotation_id):
    try:
        q = Quotation.query.filter_by(id=quotation_id, is_deleted=False).first()
        if not q:
            return jsonify({"message": "Quotation not found", "status": 0}), 404
        payments = [
            _payment_to_dict(p)
            for p in q.payments
            if not p.is_deleted
        ]
        fin = compute_quotation_financials(q)
        return jsonify(
            {"payments": payments, "financials": fin, "status": 1}
        ), 200
    except Exception as e:
        return jsonify({"success": 0, "error": str(e)}), 500


def create_quotation_payment(decoded_payload, quotation_id):
    try:
        data = request.get_json() or {}
        q = Quotation.query.filter_by(id=quotation_id, is_deleted=False).first()
        if not q:
            return jsonify({"message": "Quotation not found", "status": 0}), 404

        amount = Decimal(str(data.get("amount") or 0))
        if amount <= 0:
            return jsonify({"message": "Payment amount must be positive", "status": 0}), 400

        fin = compute_quotation_financials(q)
        remaining = Decimal(str(fin["remaining_balance"]))
        if remaining <= 0:
            return jsonify(
                {
                    "message": "This project is already fully paid. There is no outstanding balance to record.",
                    "status": 0,
                    "remaining_balance": float(remaining),
                }
            ), 400
        if amount > remaining:
            return jsonify(
                {
                    "message": (
                        f"Payment amount exceeds the outstanding balance "
                        f"(₹{remaining:,.2f}). Enter an amount up to the remaining balance."
                    ),
                    "status": 0,
                    "remaining_balance": float(remaining),
                }
            ), 400

        receipt_number = next_document_number("receipt")
        snap = payment_snapshot_for_create(q, amount)

        payment = QuotationPayment(
            quotation_id=quotation_id,
            receipt_number=receipt_number,
            payment_date=parse_date(data.get("payment_date"))
            or parse_date(request.headers.get("X-Client-Local-Date"))
            or datetime.date.today(),
            amount=amount,
            payment_method=data.get("payment_method") or "bank_transfer",
            transaction_reference=data.get("transaction_reference"),
            description=data.get("description"),
            notes=data.get("notes"),
            snapshot_total_project_amount=snap["snapshot_total_project_amount"],
            snapshot_total_paid_before=snap["snapshot_total_paid_before"],
            snapshot_total_paid_after=snap["snapshot_total_paid_after"],
            snapshot_balance_after=snap["snapshot_balance_after"],
            created_by_user_id=decoded_payload.get("user_id") if decoded_payload else None,
        )
        db.session.add(payment)
        db.session.flush()
        _audit(
            payment,
            quotation_id,
            "created",
            None,
            _payment_to_dict(payment),
            decoded_payload,
        )
        db.session.commit()
        return jsonify(
            {
                "message": "Payment recorded",
                "status": 1,
                "payment": _payment_to_dict(payment),
                "financials": compute_quotation_financials(q),
            }
        ), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def get_quotation_payment(decoded_payload, payment_id):
    try:
        payment = QuotationPayment.query.filter_by(id=payment_id, is_deleted=False).first()
        if not payment:
            return jsonify({"message": "Payment not found", "status": 0}), 404
        q = payment.quotation
        return jsonify(
            {
                "payment": _payment_to_dict(payment, include_audit=True),
                "quotation_number": q.quotation_number,
                "project_name": q.project_name,
                "client_name": q.client_name,
                "financials": compute_quotation_financials(q),
                "status": 1,
            }
        ), 200
    except Exception as e:
        return jsonify({"success": 0, "error": str(e)}), 500


def update_quotation_payment(decoded_payload, payment_id):
    try:
        data = request.get_json() or {}
        payment = QuotationPayment.query.filter_by(id=payment_id, is_deleted=False).first()
        if not payment:
            return jsonify({"message": "Payment not found", "status": 0}), 404

        q = payment.quotation
        before = _payment_to_dict(payment)

        new_amount = Decimal(str(data.get("amount", payment.amount)))
        if new_amount <= 0:
            return jsonify({"message": "Payment amount must be positive", "status": 0}), 400

        others_paid = total_paid(q) - Decimal(str(payment.amount))
        fin = compute_quotation_financials(q)
        total_project = Decimal(str(fin["total_project_amount"]))
        if others_paid + new_amount > total_project:
            return jsonify({"message": "Updated total payments would exceed project amount", "status": 0}), 400

        payment.amount = new_amount
        if "payment_date" in data:
            payment.payment_date = parse_date(data["payment_date"])
        if "payment_method" in data:
            payment.payment_method = data["payment_method"]
        if "transaction_reference" in data:
            payment.transaction_reference = data["transaction_reference"]
        if "description" in data:
            payment.description = data["description"]
        if "notes" in data:
            payment.notes = data["notes"]
        payment.updated_by_user_id = decoded_payload.get("user_id") if decoded_payload else None

        after = others_paid + new_amount
        payment.snapshot_total_project_amount = float(total_project)
        payment.snapshot_total_paid_before = float(others_paid)
        payment.snapshot_total_paid_after = float(after)
        payment.snapshot_balance_after = float(total_project - after)

        after = _payment_to_dict(payment)
        _audit(
            payment,
            q.id,
            "updated",
            before,
            after,
            decoded_payload,
            reason=data.get("reason"),
        )
        db.session.commit()
        return jsonify(
            {
                "message": "Payment updated",
                "status": 1,
                "payment": after,
                "financials": compute_quotation_financials(q),
            }
        ), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def delete_quotation_payment(decoded_payload, payment_id):
    try:
        data = request.get_json(silent=True) or {}
        payment = QuotationPayment.query.filter_by(id=payment_id, is_deleted=False).first()
        if not payment:
            return jsonify({"message": "Payment not found", "status": 0}), 404

        before = _payment_to_dict(payment)
        payment.is_deleted = True
        _audit(
            payment,
            payment.quotation_id,
            "deleted",
            before,
            None,
            decoded_payload,
            reason=data.get("reason"),
        )
        db.session.commit()
        q = Quotation.query.get(payment.quotation_id)
        return jsonify(
            {
                "message": "Payment deleted",
                "status": 1,
                "financials": compute_quotation_financials(q),
            }
        ), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def get_payment_receipt_data(decoded_payload, payment_id):
    return get_quotation_payment(decoded_payload, payment_id)


def get_payment_statement_data(decoded_payload, quotation_id):
    try:
        q = Quotation.query.filter_by(id=quotation_id, is_deleted=False).first()
        if not q:
            return jsonify({"message": "Quotation not found", "status": 0}), 404
        payments = [_payment_to_dict(p) for p in q.payments if not p.is_deleted]
        additionals = [
            {
                "additional_number": a.additional_number,
                "status": a.status,
                "final_amount": float(a.final_amount),
                "requirement_title": a.requirement_title,
            }
            for a in q.additional_quotations
            if not a.is_deleted
        ]
        return jsonify(
            {
                "quotation": {
                    "quotation_number": q.quotation_number,
                    "project_name": q.project_name,
                    "client_name": q.client_name,
                    "final_amount": float(q.final_amount),
                },
                "additional_quotations": additionals,
                "payments": payments,
                "financials": compute_quotation_financials(q),
                "status": 1,
            }
        ), 200
    except Exception as e:
        return jsonify({"success": 0, "error": str(e)}), 500