"""Eligibility Evaluation, Gap Analysis, and Alternative Scheme Recommendation routes."""

from flask import Blueprint, g, jsonify, request
from app.eligibility.engine import (
    evaluate_profile_eligibility,
    evaluate_single_scheme,
    find_alternative_schemes,
)
from app.models import Scheme
from app.utils.security import citizen_or_guest_required

eligibility_bp = Blueprint("eligibility", __name__, url_prefix="/api/eligibility")


@eligibility_bp.route("/evaluate", methods=["GET", "POST"])
@citizen_or_guest_required
def evaluate():
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    lang = request.args.get("language") or g.profile.selected_language or "en"
    if lang not in ("en", "kn"):
        lang = "en"
    result = evaluate_profile_eligibility(g.profile, lang=lang)
    return jsonify({"profile": g.profile.to_dict(), "eligibility": result}), 200


@eligibility_bp.route("/gap/<int:scheme_id>", methods=["GET"])
@citizen_or_guest_required
def gap_analysis(scheme_id: int):
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    scheme = Scheme.query.get(scheme_id)
    if not scheme or scheme.verification_status != "Verified":
        return jsonify({"error": "Verified scheme not found."}), 404
    lang = request.args.get("language") or g.profile.selected_language or "en"
    res = evaluate_single_scheme(g.profile, scheme, lang=lang)
    alternatives = find_alternative_schemes(g.profile, scheme.id, lang=lang) if res["bucket"] == "not_eligible" else []
    return jsonify({"evaluation": res, "alternatives": alternatives}), 200


@eligibility_bp.route("/alternatives/<int:scheme_id>", methods=["GET"])
@citizen_or_guest_required
def alternatives(scheme_id: int):
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    lang = request.args.get("language") or g.profile.selected_language or "en"
    alts = find_alternative_schemes(g.profile, scheme_id, lang=lang)
    return jsonify({"alternatives": alts}), 200
