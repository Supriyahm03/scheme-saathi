"""Government Scheme, Eligibility Rule, Document Checklist, Source, and Versioning models."""

from datetime import datetime, date, timezone
import json
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Scheme(db.Model):
    __tablename__ = "schemes"

    id = db.Column(db.Integer, primary_key=True)
    scheme_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name_en = db.Column(db.String(220), nullable=False)
    name_kn = db.Column(db.String(260), nullable=False)
    short_description_en = db.Column(db.Text, nullable=False)
    short_description_kn = db.Column(db.Text, nullable=False)
    detailed_description_en = db.Column(db.Text, nullable=False)
    detailed_description_kn = db.Column(db.Text, nullable=False)

    government_level = db.Column(db.String(30), nullable=False, index=True)  # Central / State
    state_applicability = db.Column(db.String(100), nullable=False, index=True)  # All India / Karnataka / etc.
    category = db.Column(db.String(100), nullable=False, index=True)
    department_en = db.Column(db.String(220), nullable=False)
    department_kn = db.Column(db.String(260), nullable=False)

    target_beneficiaries_en = db.Column(db.Text, nullable=False)
    target_beneficiaries_kn = db.Column(db.Text, nullable=False)
    purpose_en = db.Column(db.Text, nullable=False)
    purpose_kn = db.Column(db.Text, nullable=False)
    benefits_en = db.Column(db.Text, nullable=False)
    benefits_kn = db.Column(db.Text, nullable=False)
    short_benefits_en = db.Column(db.String(300), nullable=False)
    short_benefits_kn = db.Column(db.String(360), nullable=False)

    application_procedure_en = db.Column(db.Text, nullable=False)
    application_procedure_kn = db.Column(db.Text, nullable=False)
    application_mode = db.Column(db.String(30), default="Both", nullable=False)  # Online / Offline / Both

    official_application_url = db.Column(db.String(500), nullable=True)
    official_info_url = db.Column(db.String(500), nullable=True)
    official_guideline_url = db.Column(db.String(500), nullable=True)
    helpline_info = db.Column(db.String(250), nullable=True)

    verified_deadline = db.Column(db.String(50), nullable=True)  # ISO date or None
    deadline_notes = db.Column(db.String(300), nullable=True)

    source_publication_date = db.Column(db.String(40), nullable=True)
    last_verified_date = db.Column(db.Date, nullable=True)
    verification_status = db.Column(db.String(40), default="Pending Verification", nullable=False, index=True)
    current_status = db.Column(db.String(40), default="Active", nullable=False, index=True)
    status_notes = db.Column(db.Text, nullable=True)

    verified_by_admin_id = db.Column(db.Integer, db.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    verified_by_name = db.Column(db.String(100), nullable=True)
    version = db.Column(db.Integer, default=1, nullable=False)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    eligibility_rule = db.relationship("SchemeEligibilityRule", back_populates="scheme", uselist=False, cascade="all, delete-orphan")
    documents = db.relationship("SchemeDocument", back_populates="scheme", cascade="all, delete-orphan")
    sources = db.relationship("SchemeSource", back_populates="scheme", cascade="all, delete-orphan")
    versions = db.relationship("SchemeVersion", back_populates="scheme", cascade="all, delete-orphan")

    def compute_maintenance_status(self, review_days=90, overdue_days=180):
        if self.verification_status == "Pending Verification":
            return "Pending Verification"
        if not self.last_verified_date:
            return "Pending Verification"
        age_days = (date.today() - self.last_verified_date).days
        if age_days >= overdue_days:
            return "Verification Overdue"
        if age_days >= review_days:
            return "Review Due"
        return "Recently Verified"

    def to_dict(self, lang="en", include_details=True):
        use_kn = lang == "kn"
        data = {
            "id": self.id,
            "scheme_code": self.scheme_code,
            "name": self.name_kn if use_kn else self.name_en,
            "name_en": self.name_en,
            "name_kn": self.name_kn,
            "short_description": self.short_description_kn if use_kn else self.short_description_en,
            "short_description_en": self.short_description_en,
            "short_description_kn": self.short_description_kn,
            "government_level": self.government_level,
            "state_applicability": self.state_applicability,
            "category": self.category,
            "department": self.department_kn if use_kn else self.department_en,
            "department_en": self.department_en,
            "department_kn": self.department_kn,
            "short_benefits": self.short_benefits_kn if use_kn else self.short_benefits_en,
            "short_benefits_en": self.short_benefits_en,
            "short_benefits_kn": self.short_benefits_kn,
            "official_application_url": self.official_application_url,
            "official_info_url": self.official_info_url,
            "official_guideline_url": self.official_guideline_url,
            "verified_deadline": self.verified_deadline,
            "deadline_notes": self.deadline_notes,
            "last_verified_date": self.last_verified_date.isoformat() if self.last_verified_date else None,
            "source_publication_date": self.source_publication_date,
            "verification_status": self.verification_status,
            "maintenance_status": self.compute_maintenance_status(),
            "current_status": self.current_status,
            "status_notes": self.status_notes,
            "verified_by_name": self.verified_by_name,
            "version": self.version,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_details:
            data.update(
                {
                    "detailed_description": self.detailed_description_kn if use_kn else self.detailed_description_en,
                    "detailed_description_en": self.detailed_description_en,
                    "detailed_description_kn": self.detailed_description_kn,
                    "target_beneficiaries": self.target_beneficiaries_kn if use_kn else self.target_beneficiaries_en,
                    "target_beneficiaries_en": self.target_beneficiaries_en,
                    "target_beneficiaries_kn": self.target_beneficiaries_kn,
                    "purpose": self.purpose_kn if use_kn else self.purpose_en,
                    "purpose_en": self.purpose_en,
                    "purpose_kn": self.purpose_kn,
                    "benefits": self.benefits_kn if use_kn else self.benefits_en,
                    "benefits_en": self.benefits_en,
                    "benefits_kn": self.benefits_kn,
                    "application_procedure": self.application_procedure_kn if use_kn else self.application_procedure_en,
                    "application_procedure_en": self.application_procedure_en,
                    "application_procedure_kn": self.application_procedure_kn,
                    "application_mode": self.application_mode,
                    "helpline_info": self.helpline_info,
                    "eligibility_rule": self.eligibility_rule.to_dict(lang=lang) if self.eligibility_rule else None,
                    "documents": [doc.to_dict(lang=lang) for doc in self.documents],
                    "sources": [src.to_dict() for src in self.sources],
                }
            )
        return data


class SchemeEligibilityRule(db.Model):
    __tablename__ = "scheme_eligibility_rules"

    id = db.Column(db.Integer, primary_key=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), unique=True, nullable=False)

    min_age = db.Column(db.Integer, nullable=True)
    max_age = db.Column(db.Integer, nullable=True)
    max_annual_income = db.Column(db.Integer, nullable=True)
    allowed_genders_json = db.Column(db.Text, default="[]", nullable=False)
    allowed_occupations_json = db.Column(db.Text, default="[]", nullable=False)
    allowed_states_json = db.Column(db.Text, default="[]", nullable=False)
    allowed_residence_types_json = db.Column(db.Text, default="[]", nullable=False)

    requires_bpl = db.Column(db.Boolean, default=False, nullable=False)
    requires_disability = db.Column(db.Boolean, default=False, nullable=False)
    min_disability_pct = db.Column(db.Integer, nullable=True)
    requires_student = db.Column(db.Boolean, default=False, nullable=False)
    requires_farmer = db.Column(db.Boolean, default=False, nullable=False)
    requires_pregnant_or_lactating = db.Column(db.Boolean, default=False, nullable=False)
    requires_unmarried_or_widow_or_divorced = db.Column(db.String(60), nullable=True)

    conditions_text_en = db.Column(db.Text, nullable=False)
    conditions_text_kn = db.Column(db.Text, nullable=False)
    age_criteria_text_en = db.Column(db.String(200), nullable=True)
    income_criteria_text_en = db.Column(db.String(250), nullable=True)
    occupation_criteria_text_en = db.Column(db.String(250), nullable=True)
    other_conditions_text_en = db.Column(db.Text, nullable=True)

    scheme = db.relationship("Scheme", back_populates="eligibility_rule")

    def _load_list(self, raw):
        try:
            val = json.loads(raw or "[]")
            return val if isinstance(val, list) else []
        except json.JSONDecodeError:
            return []

    def to_dict(self, lang="en"):
        return {
            "id": self.id,
            "min_age": self.min_age,
            "max_age": self.max_age,
            "max_annual_income": self.max_annual_income,
            "allowed_genders": self._load_list(self.allowed_genders_json),
            "allowed_occupations": self._load_list(self.allowed_occupations_json),
            "allowed_states": self._load_list(self.allowed_states_json),
            "allowed_residence_types": self._load_list(self.allowed_residence_types_json),
            "requires_bpl": self.requires_bpl,
            "requires_disability": self.requires_disability,
            "min_disability_pct": self.min_disability_pct,
            "requires_student": self.requires_student,
            "requires_farmer": self.requires_farmer,
            "requires_pregnant_or_lactating": self.requires_pregnant_or_lactating,
            "conditions_text": self.conditions_text_kn if lang == "kn" else self.conditions_text_en,
            "conditions_text_en": self.conditions_text_en,
            "conditions_text_kn": self.conditions_text_kn,
            "age_criteria_text": self.age_criteria_text_en,
            "income_criteria_text": self.income_criteria_text_en,
            "occupation_criteria_text": self.occupation_criteria_text_en,
            "other_conditions_text": self.other_conditions_text_en,
        }


class SchemeDocument(db.Model):
    __tablename__ = "scheme_documents"

    id = db.Column(db.Integer, primary_key=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    document_name_en = db.Column(db.String(200), nullable=False)
    document_name_kn = db.Column(db.String(240), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    why_required_en = db.Column(db.String(350), nullable=False)
    why_required_kn = db.Column(db.String(400), nullable=False)
    is_mandatory = db.Column(db.Boolean, default=True, nullable=False)
    accepted_formats = db.Column(db.String(100), default="PDF, JPG, JPEG, PNG", nullable=False)
    issuing_authority = db.Column(db.String(200), nullable=True)
    where_to_get_en = db.Column(db.String(300), nullable=True)
    where_to_get_kn = db.Column(db.String(350), nullable=True)
    can_expire = db.Column(db.Boolean, default=False, nullable=False)

    scheme = db.relationship("Scheme", back_populates="documents")

    def to_dict(self, lang="en"):
        use_kn = lang == "kn"
        return {
            "id": self.id,
            "scheme_id": self.scheme_id,
            "document_name": self.document_name_kn if use_kn else self.document_name_en,
            "document_name_en": self.document_name_en,
            "document_name_kn": self.document_name_kn,
            "category": self.category,
            "why_required": self.why_required_kn if use_kn else self.why_required_en,
            "why_required_en": self.why_required_en,
            "why_required_kn": self.why_required_kn,
            "is_mandatory": self.is_mandatory,
            "accepted_formats": self.accepted_formats,
            "issuing_authority": self.issuing_authority,
            "where_to_get": self.where_to_get_kn if use_kn else self.where_to_get_en,
            "where_to_get_en": self.where_to_get_en,
            "where_to_get_kn": self.where_to_get_kn,
            "can_expire": self.can_expire,
        }


class SchemeSource(db.Model):
    __tablename__ = "scheme_sources"

    id = db.Column(db.Integer, primary_key=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    source_name = db.Column(db.String(200), nullable=False)
    source_url = db.Column(db.String(500), nullable=False)
    guideline_url = db.Column(db.String(500), nullable=True)
    source_priority = db.Column(db.String(60), default="Primary Official", nullable=False)
    publication_date = db.Column(db.String(40), nullable=True)
    last_checked_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    is_available = db.Column(db.Boolean, default=True, nullable=False)
    verification_notes = db.Column(db.Text, nullable=True)
    added_by_admin_id = db.Column(db.Integer, db.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    scheme = db.relationship("Scheme", back_populates="sources")

    def to_dict(self):
        return {
            "id": self.id,
            "scheme_id": self.scheme_id,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "guideline_url": self.guideline_url,
            "source_priority": self.source_priority,
            "publication_date": self.publication_date,
            "last_checked_at": self.last_checked_at.isoformat() if self.last_checked_at else None,
            "is_available": self.is_available,
            "verification_notes": self.verification_notes,
        }


class SchemeVersion(db.Model):
    __tablename__ = "scheme_versions"

    id = db.Column(db.Integer, primary_key=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = db.Column(db.Integer, nullable=False)
    snapshot_json = db.Column(db.Text, nullable=False)
    change_summary = db.Column(db.String(350), nullable=True)
    changed_by_admin_id = db.Column(db.Integer, db.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    scheme = db.relationship("Scheme", back_populates="versions")

    def to_dict(self):
        try:
            snapshot = json.loads(self.snapshot_json or "{}")
        except json.JSONDecodeError:
            snapshot = {}
        return {
            "id": self.id,
            "scheme_id": self.scheme_id,
            "version_number": self.version_number,
            "change_summary": self.change_summary,
            "changed_by_admin_id": self.changed_by_admin_id,
            "snapshot": snapshot,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
