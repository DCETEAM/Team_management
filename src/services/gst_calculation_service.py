"""GST calculation for quotations — single source of truth for API and PDFs."""
from decimal import Decimal, ROUND_HALF_UP


def _money(value):
    return Decimal(str(value if value is not None else 0)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def calculate_gst_amounts(
    amount_input,
    gst_enabled,
    gst_type,
    gst_inclusion,
    gst_percent,
):
    """
    amount_input: user-entered project/additional amount (base or inclusive per gst_inclusion).
    gst_type: 'cgst_sgst' | 'igst'
    gst_inclusion: 'excluded' | 'included'
    """
    if not gst_enabled or gst_percent is None:
        base = _money(amount_input)
        return {
            "base_amount": float(base),
            "cgst_amount": 0.0,
            "sgst_amount": 0.0,
            "igst_amount": 0.0,
            "total_gst_amount": 0.0,
            "final_amount": float(base),
        }

    rate = _money(gst_percent) / Decimal("100")
    inclusion = (gst_inclusion or "excluded").lower()

    if inclusion == "included":
        final = _money(amount_input)
        divisor = Decimal("1") + rate
        base = (final / divisor).quantize(Decimal("0.01"), ROUND_HALF_UP)
        total_gst = (final - base).quantize(Decimal("0.01"), ROUND_HALF_UP)
    else:
        base = _money(amount_input)
        total_gst = (base * rate).quantize(Decimal("0.01"), ROUND_HALF_UP)
        final = (base + total_gst).quantize(Decimal("0.01"), ROUND_HALF_UP)

    gst_type_norm = (gst_type or "cgst_sgst").lower()
    if gst_type_norm == "igst":
        cgst = sgst = Decimal("0")
        igst = total_gst
    else:
        half = (total_gst / 2).quantize(Decimal("0.01"), ROUND_HALF_UP)
        cgst = half
        sgst = (total_gst - half).quantize(Decimal("0.01"), ROUND_HALF_UP)
        igst = Decimal("0")

    return {
        "base_amount": float(base),
        "cgst_amount": float(cgst),
        "sgst_amount": float(sgst),
        "igst_amount": float(igst),
        "total_gst_amount": float(total_gst),
        "final_amount": float(final),
    }