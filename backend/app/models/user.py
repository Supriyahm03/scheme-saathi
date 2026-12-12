"""Citizen, Guest Session, OTP, Profile, and Family Member models."""

from datetime import datetime, timezone
import json
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class GuestSession(db.Model):
    __tablename__ = "guest_sessions"

    id = db.Column(db.Integer, primary_key=True)
    session_token_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    language = db.Column(db.String(10), default="en", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

    profile = db.relationship("CitizenProfile", back_populates="guest_session", uselist=False, cascade="all, delete-orphan")


class CitizenUser(db.Model):
    __tablename__ = "citizen_users"

    id = db.Column(db.Integer, primary_key=True)
    mobile_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    mobile_masked = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    consent_given = db.Column(db.Boolean, default=False, nullable=False)
    consent_timestamp = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime, nullable=True)

    profile = db.relationship("CitizenProfile", back_populates="citizen_user", uselist=False, cascade="all, delete-orphan")
    saved_schemes = db.relationship("SavedScheme", back_populates="citizen", cascade="all, delete-orphan")

    def to_admin_dict(self):
        return {
            "id": self.id,
            "mobile_masked": self.mobile_masked,
            "is_active": self.is_active,
            "consent_given": self.consent_given,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "has_profile": self.profile is not None,
        }


class OTPRecord(db.Model):
    __tablename__ = "otp_records"

    id = db.Column(db.Integer, primary_key=True)
    mobile_hash = db.Column(db.String(128), nullable=False, index=True)
    otp_hash = db.Column(db.String(128), nullable=False)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    used = db.Column(db.Boolean, default=False, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class CitizenProfile(db.Model):
    __tablename__ = "citizen_profiles"

    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey("citizen_users.id", ondelete="CASCADE"), nullable=True, index=True)
    guest_session_id = db.Column(db.Integer, db.ForeignKey("guest_sessions.id", ondelete="CASCADE"), nullable=True, index=True)

    full_name = db.Column(db.String(150), nullable=True)
    age = db.Column(db.Integer, nullable=True)
    date_of_birth = db.Column(db.String(20), nullable=True)
    occupation = db.Column(db.String(120), nullable=True)
    gender = db.Column(db.String(40), nullable=True)
    disability_status = db.Column(db.String(60), nullable=True)  # None, Yes, Prefer not to disclose
    disability_percentage = db.Column(db.Integer, nullable=True)
    annual_family_income = db.Column(db.Integer, nullable=True)
    pin_code = db.Column(db.String(10), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    state = db.Column(db.String(80), nullable=True)
    district = db.Column(db.String(80), nullable=True)
    residence_type = db.Column(db.String(20), nullable=True)  # Rural / Urban
    ration_card_type = db.Column(db.String(20), nullable=True)  # BPL / AAY / APL / None
    education_level = db.Column(db.String(80), nullable=True)
    is_student = db.Column(db.Boolean, nullable=True)
    is_farmer = db.Column(db.Boolean, nullable=True)
    is_pregnant_or_lactating = db.Column(db.Boolean, nullable=True)
    marital_status = db.Column(db.String(40), nullable=True)
    selected_language = db.Column(db.String(10), default="en", nullable=False)

    profile_confirmed = db.Column(db.Boolean, default=False, nullable=False)
    consent_to_save = db.Column(db.Boolean, default=False, nullable=False)
    extra_attributes_json = db.Column(db.Text, default="{}", nullable=False)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    citizen_user = db.relationship("CitizenUser", back_populates="profile")
    guest_session = db.relationship("GuestSession", back_populates="profile")
    family_members = db.relationship("FamilyMember", back_populates="profile", cascade="all, delete-orphan")
    documents = db.relationship("UploadedDocument", back_populates="profile", cascade="all, delete-orphan")
    journeys = db.relationship("SchemeJourney", back_populates="profile", cascade="all, delete-orphan")

    def compute_completion(self):
        core_fields = [
            self.full_name,
            self.age or self.date_of_birth,
            self.occupation,
            self.gender,
            self.annual_family_income is not None,
            self.pin_code,
            self.state,
            self.district,
        ]
        filled = sum(1 for item in core_fields if item not in (None, "", False))
        return int(round((filled / len(core_fields)) * 100))

    def to_dict(self, mask_sensitive=False):
        extra = {}
        try:
            extra = json.loads(self.extra_attributes_json or "{}")
        except json.JSONDecodeError:
            extra = {}

        address_val = self.address
        if mask_sensitive and address_val and len(address_val) > 8:
            address_val = address_val[:4] + "****" + address_val[-4:]

        return {
            "id": self.id,
            "is_authenticated": self.citizen_id is not None,
            "full_name": self.full_name,
            "age": self.age,
            "date_of_birth": self.date_of_birth,
            "occupation": self.occupation,
            "gender": self.gender,
            "disability_status": self.disability_status,
            "disability_percentage": self.disability_percentage,
            "annual_family_income": self.annual_family_income,
            "pin_code": self.pin_code,
            "address": address_val,
            "state": self.state,
            "district": self.district,
            "residence_type": self.residence_type,
            "ration_card_type": self.ration_card_type,
            "education_level": self.education_level,
            "is_student": self.is_student,
            "is_farmer": self.is_farmer,
            "is_pregnant_or_lactating": self.is_pregnant_or_lactating,
            "marital_status": self.marital_status,
            "selected_language": self.selected_language,
            "profile_confirmed": self.profile_confirmed,
            "consent_to_save": self.consent_to_save,
            "completion_percentage": self.compute_completion(),
            "extra_attributes": extra,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class FamilyMember(db.Model):
    __tablename__ = "family_members"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("citizen_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    relation = db.Column(db.String(60), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    age = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(40), nullable=True)
    occupation = db.Column(db.String(120), nullable=True)
    disability_status = db.Column(db.String(60), nullable=True)
    disability_percentage = db.Column(db.Integer, nullable=True)
    annual_income = db.Column(db.Integer, nullable=True)
    is_student = db.Column(db.Boolean, default=False, nullable=False)
    is_farmer = db.Column(db.Boolean, default=False, nullable=False)
    education_level = db.Column(db.String(80), nullable=True)
    consent_given = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    profile = db.relationship("CitizenProfile", back_populates="family_members")

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "relation": self.relation,
            "full_name": self.full_name,
            "age": self.age,
            "gender": self.gender,
            "occupation": self.occupation,
            "disability_status": self.disability_status,
            "disability_percentage": self.disability_percentage,
            "annual_income": self.annual_income,
            "is_student": self.is_student,
            "is_farmer": self.is_farmer,
            "education_level": self.education_level,
            "consent_given": self.consent_given,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
