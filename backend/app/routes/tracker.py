"""Scheme Journey Tracker & Saved Schemes routes (Sections 25 & 26)."""

from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models import SavedScheme, Scheme, SchemeJourney
from app.utils.security import citizen_or_guest_required, sanitize_text

tracker_bp = Blueprint("tracker", __name__, url_prefix="/api/tracker")

VALID_STAGES = [
    "Scheme discovered",
    "Eligibility reviewed",
    "Documents prepared",
    "Application started",
    "Application submitted",
    "Awaiting response",
    "Completed",
]


@tracker_bp.route("", methods=["GET"])
@citizen_or_guest_required
def list_journeys():
    if not g.profile:
        return jsonify({"journeys": [], "saved_schemes": []}), 200
    lang = request.args.get("language") or g.profile.selected_language or "en"
    journeys = SchemeJourney.query.filter_by(profile_id=g.profile.id).order_by(SchemeJourney.updated_at.desc()).all()
    saved = []
    if g.citizen:
        rows = SavedScheme.query.filter_by(citizen_id=g.citizen.id).all()
        saved = [r.scheme.to_dict(lang=lang, include_details=False) for r in rows if r.scheme]
    return (
        jsonify(
            {
                "stages": VALID_STAGES,
                "journeys": [j.to_dict(lang=lang) for j in journeys],
                "saved_schemes": saved,
                "is_persistent_account": g.citizen is not None,
                "disclaimer": "Application stages are user-maintained for personal tracking and are not live government portal statuses.",
            }
        ),
        200,
    )


@tracker_bp.route("/<int:scheme_id>", methods=["PUT", "POST"])
@citizen_or_guest_required
def upsert_journey(scheme_id: int):
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404

    data = request.get_json(silent=True) or {}
    stage = data.get("stage", "Scheme discovered")
    if stage not in VALID_STAGES:
        return jsonify({"error": f"Invalid stage. Choose from: {VALID_STAGES}"}), 400

    journey = SchemeJourney.query.filter_by(profile_id=g.profile.id, scheme_id=scheme_id).first()
    if not journey:
        journey = SchemeJourney(profile_id=g.profile.id, scheme_id=scheme_id)
        db.session.add(journey)

    journey.stage = stage
    if "notes" in data:
        journey.notes = sanitize_text(data["notes"], 500)
    if "reminder_enabled" in data:
        journey.reminder_enabled = bool(data["reminder_enabled"])

    db.session.commit()
    return jsonify({"journey": journey.to_dict(lang=g.profile.selected_language or "en")}), 200


@tracker_bp.route("/save/<int:scheme_id>", methods=["POST", "DELETE"])
@citizen_or_guest_required
def toggle_saved_scheme(scheme_id: int):
    if not g.citizen:
        return (
            jsonify(
                {
                    "error": "Optional mobile OTP login is required to permanently save schemes across sessions.",
                    "requires_optional_otp": True,
                }
            ),
            401,
        )
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404

    existing = SavedScheme.query.filter_by(citizen_id=g.citizen.id, scheme_id=scheme_id).first()
    if request.method == "DELETE":
        if existing:
            db.session.delete(existing)
            db.session.commit()
        return jsonify({"saved": False}), 200

    if not existing:
        db.session.add(SavedScheme(citizen_id=g.citizen.id, scheme_id=scheme_id))
        db.session.commit()
    return jsonify({"saved": True}), 200
