from decimal import Decimal
from src.models.quotation_model import Quotation, AdditionalQuotation, QuotationPayment


def _dec(value):
    return Decimal(str(value or 0))


def approved_additional_total(quotation):
    total = Decimal("0")
    for aq in quotation.additional_quotations:
        if aq.is_deleted:
            continue
        if (aq.status or "").lower() == "approved":
            total += _dec(aq.final_amount)
    return total


def total_paid(quotation):
    total = Decimal("0")
    for p in quotation.payments:
        if not p.is_deleted:
            total += _dec(p.amount)
    return total


def compute_quotation_financials(quotation):
    original = _dec(quotation.final_amount)
    additional = approved_additional_total(quotation)
    total_project = original + additional
    paid = total_paid(quotation)
    remaining = total_project - paid

    if paid <= 0:
        payment_status = "pending"
    elif remaining <= 0:
        payment_status = "fully_paid"
    else:
        payment_status = "partially_paid"

    return {
        "original_quotation_amount": float(original),
        "additional_quotation_amount": float(additional),
        "total_project_amount": float(total_project),
        "total_paid": float(paid),
        "remaining_balance": float(remaining),
        "payment_status": payment_status,
    }


def payment_snapshot_for_create(quotation, payment_amount):
    fin = compute_quotation_financials(quotation)
    before = _dec(fin["total_paid"])
    after = before + _dec(payment_amount)
    total_project = _dec(fin["total_project_amount"])
    return {
        "snapshot_total_project_amount": float(total_project),
        "snapshot_total_paid_before": float(before),
        "snapshot_total_paid_after": float(after),
        "snapshot_balance_after": float(total_project - after),
    }