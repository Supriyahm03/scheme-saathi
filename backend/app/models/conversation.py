"""AI Conversation, Scheme Journey Tracker, and Saved Schemes models."""

from datetime import datetime, timezone
import json
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ConversationSession(db.Model):
    __tablename__ = "conversation_sessions"

    id = db.Column(db.Integer, primary_key=True)
    session_key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("citizen_profiles.id", ondelete="CASCADE"), nullable=True, index=True)
    language = db.Column(db.String(10), default="en", nullable=False)
    mode = db.Column(db.String(30), default="assistant", nullable=False)  # registration / assistant
    registration_step = db.Column(db.Integer, default=0, nullable=False)
    context_json = db.Column(db.Text, default="{}", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    messages = db.relationship("ConversationMessage", back_populates="session", cascade="all, delete-orphan", order_by="ConversationMessage.id")

    def get_context(self):
        try:
            data = json.loads(self.context_json or "{}")
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def set_context(self, data):
        self.context_json = json.dumps(data)


class ConversationMessage(db.Model):
    __tablename__ = "conversation_messages"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    sender = db.Column(db.String(20), nullable=False)  # user / assistant
    message_text = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(10), default="en", nullable=False)
    intent = db.Column(db.String(60), nullable=True)
    extracted_data_json = db.Column(db.Text, default="{}", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    session = db.relationship("ConversationSession", back_populates="messages")

    def to_dict(self):
        try:
            extracted = json.loads(self.extracted_data_json or "{}")
        except json.JSONDecodeError:
            extracted = {}
        return {
            "id": self.id,
            "sender": self.sender,
            "message_text": self.message_text,
            "language": self.language,
            "intent": self.intent,
            "extracted_data": extracted,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SchemeJourney(db.Model):
    __tablename__ = "scheme_journeys"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("citizen_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = db.Column(db.String(60), default="Scheme discovered", nullable=False)
    notes = db.Column(db.Text, default="", nullable=False)
    reminder_enabled = db.Column(db.Boolean, default=False, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    profile = db.relationship("CitizenProfile", back_populates="journeys")
    scheme = db.relationship("Scheme")

    def to_dict(self, lang="en"):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "scheme_id": self.scheme_id,
            "scheme_code": self.scheme.scheme_code if self.scheme else None,
            "scheme_name": (self.scheme.name_kn if lang == "kn" else self.scheme.name_en) if self.scheme else None,
            "stage": self.stage,
            "notes": self.notes,
            "reminder_enabled": self.reminder_enabled,
            "verified_deadline": self.scheme.verified_deadline if self.scheme else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SavedScheme(db.Model):
    __tablename__ = "saved_schemes"

    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey("citizen_users.id", ondelete="CASCADE"), nullable=False, index=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    citizen = db.relationship("CitizenUser", back_populates="saved_schemes")
    scheme = db.relationship("Scheme")
