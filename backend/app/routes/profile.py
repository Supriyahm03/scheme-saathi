"""Citizen Profile CRUD, Confirmation, Consent, and Sample Case routes."""

from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models import CitizenProfile
from app.utils.security import citizen_or_guest_required, sanitize_text
from database.seed.sample_data import SAMPLE_CITIZEN_CASES

profile_bp = Blueprint("profile", __name__, url_prefix="/api/profile")


def _apply_profile_updates(profile: CitizenProfile, data: dict):
    string_fields = {
        "full_name": 150,
        "date_of_birth": 20,
        "occupation": 120,
        "gender": 40,
        "disability_status": 60,
        "pin_code": 10,
        "address": 300,
        "state": 80,
        "district": 80,
        "residence_type": 20,
        "ration_card_type": 20,
        "education_level": 80,
        "marital_status": 40,
    }
    for field, max_len in string_fields.items():
        if field in data and data[field] is not None:
            setattr(profile, field, sanitize_text(data[field], max_len))

    if "age" in data and data["age"] not in (None, ""):
        try:
            age_val = int(data["age"])
            if 0 <= age_val <= 120:
                profile.age = age_val
        except (TypeError, ValueError):
            pass

    if "disability_percentage" in data and data["disability_percentage"] not in (None, ""):
        try:
            pct = int(data["disability_percentage"])
            if 0 <= pct <= 100:
                profile.disability_percentage = pct
        except (TypeError, ValueError):
            pass

    if "annual_family_income" in data and data["annual_family_income"] not in (None, ""):
        try:
            inc = int(float(data["annual_family_income"]))
            if inc >= 0:
                profile.annual_family_income = inc
        except (TypeError, ValueError):
            pass

    for bool_field in ("is_student", "is_farmer", "is_pregnant_or_lactating", "consent_to_save"):
        if bool_field in data and data[bool_field] is not None:
            setattr(profile, bool_field, bool(data[bool_field]))

    if "selected_language" in data and data["selected_language"] in ("en", "kn"):
        profile.selected_language = data["selected_language"]

    # Derive helpful boolean flags from occupation if omitted
    occ_lower = (profile.occupation or "").lower()
    if "farmer" in occ_lower or "agri" in occ_lower or "cultivator" in occ_lower:
        profile.is_farmer = True
    if "student" in occ_lower:
        profile.is_student = True


@profile_bp.route("", methods=["GET"])
@citizen_or_guest_required
def get_profile():
    if not g.profile:
        return jsonify({"error": "Profile not initialized."}), 404
    mask_sensitive = request.args.get("masked", "false").lower() == "true"
    return jsonify({"profile": g.profile.to_dict(mask_sensitive=mask_sensitive)}), 200


@profile_bp.route("", methods=["PUT", "PATCH"])
@citizen_or_guest_required
def update_profile():
    if not g.profile:
        return jsonify({"error": "Profile not initialized."}), 404
    data = request.get_json(silent=True) or {}
    _apply_profile_updates(g.profile, data)
    # Any edit resets confirmation until re-confirmed if requested
    if data.get("reset_confirmation"):
        g.profile.profile_confirmed = False
    db.session.commit()
    return jsonify({"profile": g.profile.to_dict()}), 200


@profile_bp.route("/confirm", methods=["POST"])
@citizen_or_guest_required
def confirm_profile():
    """Confirm citizen profile after AI read-back and run automatic eligibility evaluation."""
    if not g.profile:
        return jsonify({"error": "Profile not initialized."}), 404

    data = request.get_json(silent=True) or {}
    if data:
        _apply_profile_updates(g.profile, data)

    g.profile.profile_confirmed = True
    if "consent_to_save" in data:
        g.profile.consent_to_save = bool(data["consent_to_save"])
    db.session.commit()

    from app.eligibility.engine import evaluate_profile_eligibility

    eligibility_results = evaluate_profile_eligibility(
        g.profile, lang=g.profile.selected_language or "en"
    )

    return (
        jsonify(
            {
                "message": "Profile confirmed successfully.",
                "profile": g.profile.to_dict(),
                "redirect_to": "/results",
                "eligibility": eligibility_results,
            }
        ),
        200,
    )


@profile_bp.route("", methods=["DELETE"])
@citizen_or_guest_required
def clear_profile():
    if not g.profile:
        return jsonify({"error": "Profile not found."}), 404
    g.profile.full_name = None
    g.profile.age = None
    g.profile.date_of_birth = None
    g.profile.occupation = None
    g.profile.gender = None
    g.profile.disability_status = None
    g.profile.disability_percentage = None
    g.profile.annual_family_income = None
    g.profile.pin_code = None
    g.profile.address = None
    g.profile.state = None
    g.profile.district = None
    g.profile.residence_type = None
    g.profile.ration_card_type = None
    g.profile.education_level = None
    g.profile.is_student = None
    g.profile.is_farmer = None
    g.profile.is_pregnant_or_lactating = None
    g.profile.marital_status = None
    g.profile.profile_confirmed = False
    g.profile.consent_to_save = False
    db.session.commit()
    return jsonify({"message": "Profile cleared.", "profile": g.profile.to_dict()}), 200


@profile_bp.route("/sample-cases", methods=["GET"])
def list_sample_cases():
    return jsonify({"cases": SAMPLE_CITIZEN_CASES}), 200


@profile_bp.route("/load-sample/<case_id>", methods=["POST"])
@citizen_or_guest_required
def load_sample_case(case_id: str):
    if not g.profile:
        return jsonify({"error": "Profile not initialized."}), 404
    match = next((c for c in SAMPLE_CITIZEN_CASES if c["case_id"] == case_id), None)
    if not match:
        return jsonify({"error": "Sample case not found."}), 404

    _apply_profile_updates(g.profile, match["profile"])
    g.profile.profile_confirmed = True
    db.session.commit()
    return jsonify({"profile": g.profile.to_dict(), "case": match}), 200
