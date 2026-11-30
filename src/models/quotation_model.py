import datetime
from src import db

DEFAULT_DISCLAIMER = (
    "Any additional requirements, modifications, or features requested beyond the "
    "scope of this quotation will be considered additional work and will be charged "
    "separately. Such requirements may also affect the project delivery timeline and "
    "will be implemented only after client approval."
)


class DocumentSequence(db.Model):
    __tablename__ = "document_sequences"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    doc_type = db.Column(db.String(40), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    last_number = db.Column(db.Integer, default=0, nullable=False)
    __table_args__ = (
        db.UniqueConstraint("doc_type", "year", name="uq_document_sequence_type_year"),
    )


class Quotation(db.Model):
    __tablename__ = "quotations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    quotation_number = db.Column(db.String(32), unique=True, nullable=False)

    project_name = db.Column(db.String(300), nullable=False)
    client_name = db.Column(db.String(200), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=True)

    client_email = db.Column(db.String(150), nullable=True)
    client_phone = db.Column(db.String(30), nullable=True)
    client_address = db.Column(db.Text, nullable=True)
    project_description = db.Column(db.Text, nullable=True)
    reference_number = db.Column(db.String(80), nullable=True)

    quotation_date = db.Column(db.Date, nullable=True)
    project_start_date = db.Column(db.Date, nullable=True)
    expected_completion_date = db.Column(db.Date, nullable=True)
    project_duration = db.Column(db.String(120), nullable=True)
    payment_terms = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    validity_period = db.Column(db.String(120), nullable=True)

    status = db.Column(db.String(30), default="draft", nullable=False)

    gst_enabled = db.Column(db.Boolean, default=False, nullable=False)
    gst_type = db.Column(db.String(20), nullable=True)  # cgst_sgst | igst
    gst_inclusion = db.Column(db.String(20), nullable=True)  # included | excluded
    gst_percent = db.Column(db.Numeric(6, 2), nullable=True)

    base_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    cgst_amount = db.Column(db.Numeric(14, 2), default=0)
    sgst_amount = db.Column(db.Numeric(14, 2), default=0)
    igst_amount = db.Column(db.Numeric(14, 2), default=0)
    total_gst_amount = db.Column(db.Numeric(14, 2), default=0)
    final_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)

    disclaimer_text = db.Column(db.Text, nullable=True)

    created_by_user_id = db.Column(db.Integer, nullable=True)
    updated_by_user_id = db.Column(db.Integer, nullable=True)
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )

    client = db.relationship("Client", backref="quotations")
    features = db.relationship(
        "QuotationFeature",
        backref="quotation",
        cascade="all, delete-orphan",
        order_by="QuotationFeature.sort_order",
    )
    additional_quotations = db.relationship(
        "AdditionalQuotation",
        backref="parent_quotation",
        foreign_keys="AdditionalQuotation.parent_quotation_id",
        cascade="all, delete-orphan",
    )
    payments = db.relationship(
        "QuotationPayment",
        backref="quotation",
        cascade="all, delete-orphan",
        order_by="QuotationPayment.payment_date",
    )


class QuotationFeature(db.Model):
    __tablename__ = "quotation_features"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    quotation_id = db.Column(
        db.Integer, db.ForeignKey("quotations.id"), nullable=False
    )
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text, nullable=True)
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)


class AdditionalQuotation(db.Model):
    __tablename__ = "additional_quotations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    parent_quotation_id = db.Column(
        db.Integer, db.ForeignKey("quotations.id"), nullable=False
    )
    additional_number = db.Column(db.String(32), unique=True, nullable=False)

    requirement_title = db.Column(db.String(300), nullable=False)
    requirement_description = db.Column(db.Text, nullable=True)
    project_name = db.Column(db.String(300), nullable=True)
    client_name = db.Column(db.String(200), nullable=True)
    estimated_additional_days = db.Column(db.Integer, nullable=True)
    revised_delivery_date = db.Column(db.Date, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), default="draft", nullable=False)

    gst_enabled = db.Column(db.Boolean, default=False, nullable=False)
    gst_type = db.Column(db.String(20), nullable=True)
    gst_inclusion = db.Column(db.String(20), nullable=True)
    gst_percent = db.Column(db.Numeric(6, 2), nullable=True)
    base_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    cgst_amount = db.Column(db.Numeric(14, 2), default=0)
    sgst_amount = db.Column(db.Numeric(14, 2), default=0)
    igst_amount = db.Column(db.Numeric(14, 2), default=0)
    total_gst_amount = db.Column(db.Numeric(14, 2), default=0)
    final_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)

    is_deleted = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )

    features = db.relationship(
        "AdditionalQuotationFeature",
        backref="additional_quotation",
        cascade="all, delete-orphan",
        order_by="AdditionalQuotationFeature.sort_order",
    )


class AdditionalQuotationFeature(db.Model):
    __tablename__ = "additional_quotation_features"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    additional_quotation_id = db.Column(
        db.Integer, db.ForeignKey("additional_quotations.id"), nullable=False
    )
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text, nullable=True)
    sort_order = db.Column(db.Integer, default=0, nullable=False)


class QuotationPayment(db.Model):
    __tablename__ = "quotation_payments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    quotation_id = db.Column(
        db.Integer, db.ForeignKey("quotations.id"), nullable=False
    )
    receipt_number = db.Column(db.String(32), unique=True, nullable=False)

    payment_date = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    payment_method = db.Column(db.String(40), nullable=False)
    transaction_reference = db.Column(db.String(120), nullable=True)
    description = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    snapshot_total_project_amount = db.Column(db.Numeric(14, 2), nullable=True)
    snapshot_total_paid_before = db.Column(db.Numeric(14, 2), nullable=True)
    snapshot_total_paid_after = db.Column(db.Numeric(14, 2), nullable=True)
    snapshot_balance_after = db.Column(db.Numeric(14, 2), nullable=True)

    created_by_user_id = db.Column(db.Integer, nullable=True)
    updated_by_user_id = db.Column(db.Integer, nullable=True)
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )

    audit_logs = db.relationship(
        "PaymentAuditLog", backref="payment", cascade="all, delete-orphan"
    )


class PaymentAuditLog(db.Model):
    __tablename__ = "payment_audit_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    payment_id = db.Column(
        db.Integer, db.ForeignKey("quotation_payments.id"), nullable=True
    )
    quotation_id = db.Column(db.Integer, nullable=False)
    action = db.Column(db.String(20), nullable=False)  # created | updated | deleted
    before_data = db.Column(db.JSON, nullable=True)
    after_data = db.Column(db.JSON, nullable=True)
    edited_by_user_id = db.Column(db.Integer, nullable=True)
    edited_by_role = db.Column(db.String(50), nullable=True)
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)