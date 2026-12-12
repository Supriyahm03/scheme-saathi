"""Uploaded document and checklist readiness models."""

from datetime import datetime, timezone
import json
from app.document_processing.validation import MANUAL_REVIEW_NOTE_PREFIX, build_document_validation
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UploadedDocument(db.Model):
    __tablename__ = "uploaded_documents"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("citizen_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="SET NULL"), nullable=True, index=True)
    scheme_document_id = db.Column(db.Integer, db.ForeignKey("scheme_documents.id", ondelete="SET NULL"), nullable=True)

    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(100), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)

    document_category = db.Column(db.String(100), nullable=True)
    extracted_text = db.Column(db.Text, default="", nullable=False)
    extracted_fields_json = db.Column(db.Text, default="{}", nullable=False)

    expiry_date_detected = db.Column(db.String(30), nullable=True)
    expiry_status = db.Column(db.String(80), default="Manual verification required", nullable=False)
    profile_match_status = db.Column(db.String(80), default="Manual verification required", nullable=False)
    comparison_notes_json = db.Column(db.Text, default="[]", nullable=False)
    readiness_status = db.Column(db.String(80), default="Uploaded", nullable=False)
    ocr_engine_used = db.Column(db.String(60), default="none", nullable=False)

    uploaded_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    profile = db.relationship("CitizenProfile", back_populates="documents")

    def to_dict(self):
        try:
            fields = json.loads(self.extracted_fields_json or "{}")
        except json.JSONDecodeError:
            fields = {}
        if not isinstance(fields, dict):
            fields = {}
        try:
            notes = json.loads(self.comparison_notes_json or "[]")
        except json.JSONDecodeError:
            notes = []
        if not isinstance(notes, list):
            notes = []
        manual_reviewed_at = next(
            (
                note[len(MANUAL_REVIEW_NOTE_PREFIX):]
                for note in reversed(notes)
                if isinstance(note, str) and note.startswith(MANUAL_REVIEW_NOTE_PREFIX)
            ),
            None,
        )
        notes = [
            note for note in notes
            if not (isinstance(note, str) and note.startswith(MANUAL_REVIEW_NOTE_PREFIX))
        ]
        expected_category = None
        expected_document_name = None
        if self.scheme_document_id:
            from app.models.scheme import SchemeDocument
            scheme_doc = db.session.get(SchemeDocument, self.scheme_document_id)
            if scheme_doc:
                expected_category = scheme_doc.category
                expected_document_name = scheme_doc.document_name_en

        validation = build_document_validation(
            document_category=self.document_category or "Unreadable document",
            extracted_fields=fields,
            expiry_status=self.expiry_status,
            readable=self.document_category not in (None, "Unreadable document"),
            manual_reviewed_at=manual_reviewed_at,
            expected_category=expected_category,
            expected_document_name=expected_document_name,
        )

        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "scheme_id": self.scheme_id,
            "scheme_document_id": self.scheme_document_id,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "document_category": self.document_category,
            "extracted_text_preview": (self.extracted_text or "")[:600],
            "extracted_fields": fields,
            "expiry_date_detected": self.expiry_date_detected,
            "expiry_status": self.expiry_status,
            "profile_match_status": self.profile_match_status,
            "comparison_notes": notes,
            "validation": validation,
            "readiness_status": self.readiness_status,
            "ocr_engine_used": self.ocr_engine_used,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
        }


class DocumentChecklistStatus(db.Model):
    __tablename__ = "document_checklist_statuses"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("citizen_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    scheme_document_id = db.Column(db.Integer, db.ForeignKey("scheme_documents.id", ondelete="CASCADE"), nullable=False)
    status = db.Column(db.String(80), default="Not uploaded", nullable=False)
    uploaded_document_id = db.Column(db.Integer, db.ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "scheme_id": self.scheme_id,
            "scheme_document_id": self.scheme_document_id,
            "status": self.status,
            "uploaded_document_id": self.uploaded_document_id,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
