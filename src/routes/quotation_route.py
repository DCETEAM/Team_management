from flask import Blueprint
from src.utils.jwt import token_required
from src.utils.db_retry import with_db_reconnect
from src.utils.quotation_auth import quotation_superadmin_required
from src.controllers import quotation_controller as qc
from src.controllers import quotation_payment_controller as qpc

quotation_bp = Blueprint("quotations", __name__, url_prefix="/api/v1/quotations")


@quotation_bp.route("/dashboard", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def dashboard_route(decoded_payload):
    return qc.get_quotation_dashboard(decoded_payload)


@quotation_bp.route("/", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def list_route(decoded_payload):
    return qc.list_quotations(decoded_payload)


@quotation_bp.route("/", methods=["POST"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def create_route(decoded_payload):
    return qc.create_quotation(decoded_payload)


@quotation_bp.route("/<int:quotation_id>", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def get_route(decoded_payload, quotation_id):
    return qc.get_quotation(decoded_payload, quotation_id)


@quotation_bp.route("/<int:quotation_id>", methods=["PUT"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def update_route(decoded_payload, quotation_id):
    return qc.update_quotation(decoded_payload, quotation_id)


@quotation_bp.route("/<int:quotation_id>", methods=["DELETE"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def delete_route(decoded_payload, quotation_id):
    return qc.delete_quotation(decoded_payload, quotation_id)


@quotation_bp.route("/<int:quotation_id>/pdf-data", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def pdf_data_route(decoded_payload, quotation_id):
    return qc.get_quotation_pdf_data(decoded_payload, quotation_id)


@quotation_bp.route("/<int:quotation_id>/additional", methods=["POST"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def create_additional_route(decoded_payload, quotation_id):
    return qc.create_additional_quotation(decoded_payload, quotation_id)


@quotation_bp.route("/additional/<int:additional_id>", methods=["PUT"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def update_additional_route(decoded_payload, additional_id):
    return qc.update_additional_quotation(decoded_payload, additional_id)


@quotation_bp.route("/additional/<int:additional_id>/approve", methods=["POST"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def approve_additional_route(decoded_payload, additional_id):
    return qc.approve_additional_quotation(decoded_payload, additional_id)


@quotation_bp.route("/additional/<int:additional_id>/reject", methods=["POST"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def reject_additional_route(decoded_payload, additional_id):
    return qc.reject_additional_quotation(decoded_payload, additional_id)


@quotation_bp.route("/<int:quotation_id>/payments", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def list_payments_route(decoded_payload, quotation_id):
    return qpc.list_quotation_payments(decoded_payload, quotation_id)


@quotation_bp.route("/<int:quotation_id>/payments", methods=["POST"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def create_payment_route(decoded_payload, quotation_id):
    return qpc.create_quotation_payment(decoded_payload, quotation_id)


@quotation_bp.route("/payments/<int:payment_id>", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def get_payment_route(decoded_payload, payment_id):
    return qpc.get_quotation_payment(decoded_payload, payment_id)


@quotation_bp.route("/payments/<int:payment_id>", methods=["PUT"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def update_payment_route(decoded_payload, payment_id):
    return qpc.update_quotation_payment(decoded_payload, payment_id)


@quotation_bp.route("/payments/<int:payment_id>", methods=["DELETE"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def delete_payment_route(decoded_payload, payment_id):
    return qpc.delete_quotation_payment(decoded_payload, payment_id)


@quotation_bp.route("/payments/<int:payment_id>/receipt-data", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def receipt_data_route(decoded_payload, payment_id):
    return qpc.get_payment_receipt_data(decoded_payload, payment_id)


@quotation_bp.route("/<int:quotation_id>/payment-statement", methods=["GET"])
@token_required
@quotation_superadmin_required
@with_db_reconnect
def statement_data_route(decoded_payload, quotation_id):
    return qpc.get_payment_statement_data(decoded_payload, quotation_id)