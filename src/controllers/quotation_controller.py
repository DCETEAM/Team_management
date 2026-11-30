from decimal import Decimal
from flask import jsonify, request
from sqlalchemy import or_, desc, asc
from src import db
from src.models.quotation_model import (
    Quotation,
    QuotationFeature,
    AdditionalQuotation,
    AdditionalQuotationFeature,
    DEFAULT_DISCLAIMER,
)
from src.services.gst_calculation_service import calculate_gst_amounts
from src.services.document_number_service import next_document_number
from src.services.quotation_financial_service import compute_quotation_financials
from src.utils.date_utils import parse_date, safe_isoformat


def _parse_optional_int(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _apply_gst_to_entity(entity, data):
    amount_input = data.get("amount_input", data.get("base_amount", 0))
    gst = calculate_gst_amounts(
        amount_input,
        data.get("gst_enabled", False),
        data.get("gst_type"),
        data.get("gst_inclusion"),
        data.get("gst_percent"),
    )
    entity.gst_enabled = bool(data.get("gst_enabled"))
    entity.gst_type = data.get("gst_type") if entity.gst_enabled else None
    entity.gst_inclusion = data.get("gst_inclusion") if entity.gst_enabled else None
    entity.gst_percent = data.get("gst_percent") if entity.gst_enabled else None
    entity.base_amount = gst["base_amount"]
    entity.cgst_amount = gst["cgst_amount"]
    entity.sgst_amount = gst["sgst_amount"]
    entity.igst_amount = gst["igst_amount"]
    entity.total_gst_amount = gst["total_gst_amount"]
    entity.final_amount = gst["final_amount"]


def _serialize_features(features):
    return [
        {
            "id": f.id,
            "title": f.title,
            "description": f.description,
            "sort_order": f.sort_order,
        }
        for f in features
    ]


def _serialize_additional(aq):
    return {
        "id": aq.id,
        "parent_quotation_id": aq.parent_quotation_id,
        "additional_number": aq.additional_number,
        "requirement_title": aq.requirement_title,
        "requirement_description": aq.requirement_description,
        "project_name": aq.project_name,
        "client_name": aq.client_name,
        "status": aq.status,
        "estimated_additional_days": aq.estimated_additional_days,
        "revised_delivery_date": safe_isoformat(aq.revised_delivery_date),
        "notes": aq.notes,
        "gst_enabled": aq.gst_enabled,
        "gst_type": aq.gst_type,
        "gst_inclusion": aq.gst_inclusion,
        "gst_percent": float(aq.gst_percent) if aq.gst_percent is not None else None,
        "base_amount": float(aq.base_amount),
        "cgst_amount": float(aq.cgst_amount),
        "sgst_amount": float(aq.sgst_amount),
        "igst_amount": float(aq.igst_amount),
        "total_gst_amount": float(aq.total_gst_amount),
        "final_amount": float(aq.final_amount),
        "features": _serialize_features(aq.features),
        "created_at": safe_isoformat(aq.created_at),
    }


def _serialize_quotation(q, include_features=True, include_payments=False):
    data = {
        "id": q.id,
        "quotation_number": q.quotation_number,
        "project_name": q.project_name,
        "client_name": q.client_name,
        "client_id": q.client_id,
        "client_email": q.client_email,
        "client_phone": q.client_phone,
        "client_address": q.client_address,
        "project_description": q.project_description,
        "reference_number": q.reference_number,
        "quotation_date": safe_isoformat(q.quotation_date),
        "project_start_date": safe_isoformat(q.project_start_date),
        "expected_completion_date": safe_isoformat(q.expected_completion_date),
        "project_duration": q.project_duration,
        "payment_terms": q.payment_terms,
        "notes": q.notes,
        "validity_period": q.validity_period,
        "status": q.status,
        "gst_enabled": q.gst_enabled,
        "gst_type": q.gst_type,
        "gst_inclusion": q.gst_inclusion,
        "gst_percent": float(q.gst_percent) if q.gst_percent is not None else None,
        "base_amount": float(q.base_amount),
        "cgst_amount": float(q.cgst_amount),
        "sgst_amount": float(q.sgst_amount),
        "igst_amount": float(q.igst_amount),
        "total_gst_amount": float(q.total_gst_amount),
        "final_amount": float(q.final_amount),
        "disclaimer_text": q.disclaimer_text or DEFAULT_DISCLAIMER,
        "created_at": safe_isoformat(q.created_at),
        "updated_at": safe_isoformat(q.updated_at),
        "financials": compute_quotation_financials(q),
    }
    if include_features:
        data["features"] = _serialize_features(q.features)
    data["additional_quotations"] = [
        _serialize_additional(a)
        for a in q.additional_quotations
        if not a.is_deleted
    ]
    if include_payments:
        from src.controllers.quotation_payment_controller import _payment_to_dict
        data["payments"] = [_payment_to_dict(p) for p in q.payments if not p.is_deleted]
    return data


def get_quotation_dashboard(decoded_payload):
    try:
        qs = Quotation.query.filter_by(is_deleted=False).all()
        total_quotations = len(qs)
        approved = [q for q in qs if (q.status or "").lower() == "approved"]
        total_original = sum(Decimal(str(q.final_amount)) for q in qs)
        total_additional = Decimal("0")
        total_received = Decimal("0")
        total_outstanding = Decimal("0")
        partial = fully = 0
        status_counts = {}
        monthly_payments = {}
        monthly_quotation = {}

        for q in qs:
            fin = compute_quotation_financials(q)
            total_received += Decimal(str(fin["total_paid"]))
            total_outstanding += Decimal(str(fin["remaining_balance"]))
            total_additional += Decimal(str(fin["additional_quotation_amount"]))
            st = fin["payment_status"]
            if st == "partially_paid":
                partial += 1
            elif st == "fully_paid":
                fully += 1
            status_counts[q.status] = status_counts.get(q.status, 0) + 1
            if q.quotation_date:
                mk = q.quotation_date.strftime("%Y-%m")
                monthly_quotation[mk] = monthly_quotation.get(mk, 0) + float(q.final_amount)
            for p in q.payments:
                if p.is_deleted:
                    continue
                if p.payment_date:
                    mk = p.payment_date.strftime("%Y-%m")
                    monthly_payments[mk] = monthly_payments.get(mk, 0) + float(p.amount)

        return jsonify(
            {
                "status": 1,
                "summary": {
                    "total_quotations": total_quotations,
                    "approved_quotations": len(approved),
                    "total_original_quotation_value": float(total_original),
                    "total_approved_additional_value": float(total_additional),
                    "total_project_value": float(total_original + total_additional),
                    "total_amount_received": float(total_received),
                    "total_outstanding_amount": float(total_outstanding),
                    "partially_paid_projects": partial,
                    "fully_paid_projects": fully,
                },
                "quotation_status_distribution": status_counts,
                "monthly_payment_collection": [
                    {"month": k, "amount": v}
                    for k, v in sorted(monthly_payments.items())
                ],
                "monthly_quotation_value": [
                    {"month": k, "amount": v}
                    for k, v in sorted(monthly_quotation.items())
                ],
                "projects_overview": [
                    {
                        "quotation_id": q.id,
                        "project_name": q.project_name,
                        "client_name": q.client_name,
                        "quotation_number": q.quotation_number,
                        **compute_quotation_financials(q),
                    }
                    for q in qs
                ],
            }
        ), 200
    except Exception as e:
        return jsonify({"success": 0, "error": str(e)}), 500


def list_quotations(decoded_payload):
    try:
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", 20)), 1), 100)
        search = (request.args.get("search") or "").strip()
        status = (request.args.get("status") or "").strip()
        sort = request.args.get("sort", "created_at")
        order = request.args.get("order", "desc")

        query = Quotation.query.filter_by(is_deleted=False)
        if search:
            like = f"%{search}%"
            query = query.filter(
                or_(
                    Quotation.quotation_number.ilike(like),
                    Quotation.project_name.ilike(like),
                    Quotation.client_name.ilike(like),
                )
            )
        if status:
            query = query.filter(Quotation.status == status.lower())

        sort_col = getattr(Quotation, sort, Quotation.created_at)
        query = query.order_by(desc(sort_col) if order == "desc" else asc(sort_col))

        total = query.count()
        items = query.offset((page - 1) * per_page).limit(per_page).all()
        return jsonify(
            {
                "status": 1,
                "quotations": [_serialize_quotation(q, include_features=False) for q in items],
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "pages": (total + per_page - 1) // per_page,
                },
            }
        ), 200
    except Exception as e:
        return jsonify({"success": 0, "error": str(e)}), 500


def _sync_features(quotation, features_data):
    QuotationFeature.query.filter_by(quotation_id=quotation.id).delete()
    for idx, feat in enumerate(features_data or []):
        if not (feat.get("title") or "").strip():
            continue
        db.session.add(
            QuotationFeature(
                quotation_id=quotation.id,
                title=feat["title"].strip(),
                description=feat.get("description"),
                sort_order=feat.get("sort_order", idx),
            )
        )


def _sync_additional_features(additional, features_data):
    AdditionalQuotationFeature.query.filter_by(
        additional_quotation_id=additional.id
    ).delete()
    for idx, feat in enumerate(features_data or []):
        if not (feat.get("title") or "").strip():
            continue
        db.session.add(
            AdditionalQuotationFeature(
                additional_quotation_id=additional.id,
                title=feat["title"].strip(),
                description=feat.get("description"),
                sort_order=feat.get("sort_order", idx),
            )
        )


def create_quotation(decoded_payload):
    try:
        data = request.get_json() or {}
        project_name = (data.get("project_name") or "").strip()
        client_name = (data.get("client_name") or "").strip()
        if not project_name or not client_name:
            return jsonify({"message": "Project name and client name are required", "status": 0}), 400

        quotation_number = next_document_number("quotation")

        q = Quotation(
            quotation_number=quotation_number,
            project_name=project_name,
            client_name=client_name,
            client_id=data.get("client_id"),
            client_email=data.get("client_email"),
            client_phone=data.get("client_phone"),
            client_address=data.get("client_address"),
            project_description=data.get("project_description"),
            reference_number=data.get("reference_number"),
            quotation_date=parse_date(data.get("quotation_date")),
            project_start_date=parse_date(data.get("project_start_date")),
            expected_completion_date=parse_date(data.get("expected_completion_date")),
            project_duration=data.get("project_duration"),
            payment_terms=data.get("payment_terms"),
            notes=data.get("notes"),
            validity_period=data.get("validity_period"),
            status=(data.get("status") or "draft").lower(),
            disclaimer_text=data.get("disclaimer_text") or DEFAULT_DISCLAIMER,
            created_by_user_id=decoded_payload.get("user_id") if decoded_payload else None,
        )
        _apply_gst_to_entity(q, data)
        db.session.add(q)
        db.session.flush()
        _sync_features(q, data.get("features"))
        db.session.commit()
        return jsonify(
            {"message": "Quotation created", "status": 1, "quotation": _serialize_quotation(q)}
        ), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def get_quotation(decoded_payload, quotation_id):
    try:
        q = Quotation.query.filter_by(id=quotation_id, is_deleted=False).first()
        if not q:
            return jsonify({"message": "Quotation not found", "status": 0}), 404
        return jsonify({"status": 1, "quotation": _serialize_quotation(q, include_payments=True)}), 200
    except Exception as e:
        return jsonify({"success": 0, "error": str(e)}), 500


def update_quotation(decoded_payload, quotation_id):
    try:
        data = request.get_json() or {}
        q = Quotation.query.filter_by(id=quotation_id, is_deleted=False).first()
        if not q:
            return jsonify({"message": "Quotation not found", "status": 0}), 404

        for field in (
            "project_name",
            "client_name",
            "client_email",
            "client_phone",
            "client_address",
            "project_description",
            "reference_number",
            "project_duration",
            "payment_terms",
            "notes",
            "validity_period",
            "disclaimer_text",
        ):
            if field in data:
                setattr(q, field, data[field])
        if "client_id" in data:
            q.client_id = data["client_id"]
        if "status" in data:
            q.status = (data["status"] or "draft").lower()
        for dfield in (
            "quotation_date",
            "project_start_date",
            "expected_completion_date",
        ):
            if dfield in data:
                setattr(q, dfield, parse_date(data[dfield]))
        if any(k in data for k in ("amount_input", "base_amount", "gst_enabled", "gst_type", "gst_inclusion", "gst_percent")):
            _apply_gst_to_entity(q, data)
        if "features" in data:
            _sync_features(q, data["features"])
        q.updated_by_user_id = decoded_payload.get("user_id") if decoded_payload else None
        db.session.commit()
        return jsonify({"status": 1, "quotation": _serialize_quotation(q)}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def delete_quotation(decoded_payload, quotation_id):
    try:
        q = Quotation.query.filter_by(id=quotation_id, is_deleted=False).first()
        if not q:
            return jsonify({"message": "Quotation not found", "status": 0}), 404
        active_payments = [p for p in q.payments if not p.is_deleted]
        if active_payments:
            return jsonify(
                {"message": "Cannot delete quotation with payment records", "status": 0}
            ), 400
        q.is_deleted = True
        db.session.commit()
        return jsonify({"message": "Quotation deleted", "status": 1}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def get_quotation_pdf_data(decoded_payload, quotation_id):
    return get_quotation(decoded_payload, quotation_id)


def create_additional_quotation(decoded_payload, parent_id):
    try:
        data = request.get_json() or {}
        parent = Quotation.query.filter_by(id=parent_id, is_deleted=False).first()
        if not parent:
            return jsonify({"message": "Parent quotation not found", "status": 0}), 404

        title = (data.get("requirement_title") or "").strip()
        if not title:
            return jsonify({"message": "Additional requirement title is required", "status": 0}), 400

        aq = AdditionalQuotation(
            parent_quotation_id=parent_id,
            additional_number=next_document_number("additional_quotation"),
            requirement_title=title,
            requirement_description=data.get("requirement_description"),
            project_name=data.get("project_name") or parent.project_name,
            client_name=data.get("client_name") or parent.client_name,
            estimated_additional_days=_parse_optional_int(data.get("estimated_additional_days")),
            revised_delivery_date=parse_date(data.get("revised_delivery_date")),
            notes=data.get("notes"),
            status=(data.get("status") or "draft").lower(),
        )
        _apply_gst_to_entity(aq, data)
        db.session.add(aq)
        db.session.flush()
        _sync_additional_features(aq, data.get("features"))
        db.session.commit()
        return jsonify({"status": 1, "additional_quotation": _serialize_additional(aq)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def update_additional_quotation(decoded_payload, additional_id):
    try:
        data = request.get_json() or {}
        aq = AdditionalQuotation.query.filter_by(id=additional_id, is_deleted=False).first()
        if not aq:
            return jsonify({"message": "Additional quotation not found", "status": 0}), 404

        for field in ("requirement_title", "requirement_description", "project_name", "client_name", "notes"):
            if field in data:
                setattr(aq, field, data[field])
        if "estimated_additional_days" in data:
            aq.estimated_additional_days = _parse_optional_int(data.get("estimated_additional_days"))
        if "revised_delivery_date" in data:
            aq.revised_delivery_date = parse_date(data["revised_delivery_date"])
        if "status" in data and (aq.status or "").lower() != "approved":
            aq.status = (data["status"] or "draft").lower()
        if any(k in data for k in ("amount_input", "gst_enabled", "gst_percent")):
            _apply_gst_to_entity(aq, data)
        if "features" in data:
            _sync_additional_features(aq, data["features"])
        db.session.commit()
        return jsonify({"status": 1, "additional_quotation": _serialize_additional(aq)}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def approve_additional_quotation(decoded_payload, additional_id):
    try:
        aq = AdditionalQuotation.query.filter_by(id=additional_id, is_deleted=False).first()
        if not aq:
            return jsonify({"message": "Additional quotation not found", "status": 0}), 404
        aq.status = "approved"
        db.session.commit()
        return jsonify(
            {
                "status": 1,
                "additional_quotation": _serialize_additional(aq),
                "financials": compute_quotation_financials(aq.parent_quotation),
            }
        ), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500


def reject_additional_quotation(decoded_payload, additional_id):
    try:
        aq = AdditionalQuotation.query.filter_by(id=additional_id, is_deleted=False).first()
        if not aq:
            return jsonify({"message": "Additional quotation not found", "status": 0}), 404
        aq.status = "rejected"
        db.session.commit()
        return jsonify(
            {
                "status": 1,
                "additional_quotation": _serialize_additional(aq),
                "financials": compute_quotation_financials(aq.parent_quotation),
            }
        ), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": 0, "error": str(e)}), 500