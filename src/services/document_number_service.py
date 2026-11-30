"""Atomic document numbers: QT-, AQ-, REC- per year."""
import datetime
from src import db
from src.models.quotation_model import DocumentSequence

PREFIX = {
    "quotation": "QT",
    "additional_quotation": "AQ",
    "receipt": "REC",
}


def next_document_number(doc_type, year=None):
    year = year or datetime.datetime.utcnow().year
    prefix = PREFIX.get(doc_type)
    if not prefix:
        raise ValueError(f"Unknown doc_type: {doc_type}")

    # Avoid with_for_update() — breaks on some SQLite/MySQL setups outside explicit transactions.
    seq = DocumentSequence.query.filter_by(doc_type=doc_type, year=year).first()
    if not seq:
        seq = DocumentSequence(doc_type=doc_type, year=year, last_number=0)
        db.session.add(seq)
        db.session.flush()

    seq.last_number = (seq.last_number or 0) + 1
    db.session.flush()
    number = f"{prefix}-{year}-{seq.last_number:04d}"
    return number