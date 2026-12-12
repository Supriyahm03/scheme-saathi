"""Family Benefit Finder routes (Section 21)."""

from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models import FamilyMember
from app.eligibility.engine import evaluate_family_member_eligibility
from app.utils.security import citizen_or_guest_required, sanitize_text

family_bp = Blueprint("family", __name__, url_prefix="/api/family")


@family_bp.route("", methods=["GET"])
@citizen_or_guest_required
def list_family():
    if not g.profile:
        return jsonify({"members": []}), 200
    members = FamilyMember.query.filter_by(profile_id=g.profile.id).all()
    return jsonify({"members": [m.to_dict() for m in members]}), 200


@family_bp.route("", methods=["POST"])
@citizen_or_guest_required
def add_family_member():
    if not g.profile:
        return jsonify({"error": "Profile required."}), 404
    data = request.get_json(silent=True) or {}
    if not data.get("consent_given", False):
        return jsonify({"error": "Consent is required to add a family member."}), 400
    full_name = sanitize_text(data.get("full_name"), 150)
    relation = sanitize_text(data.get("relation"), 60)
    if not full_name or not relation:
        return jsonify({"error": "Family member name and relation are required."}), 400

    member = FamilyMember(
        profile_id=g.profile.id,
        relation=relation,
        full_name=full_name,
        age=int(data["age"]) if data.get("age") not in (None, "") else None,
        gender=sanitize_text(data.get("gender"), 40) or None,
        occupation=sanitize_text(data.get("occupation"), 120) or None,
        disability_status=sanitize_text(data.get("disability_status"), 60) or None,
        disability_percentage=int(data["disability_percentage"]) if data.get("disability_percentage") not in (None, "") else None,
        annual_income=int(float(data["annual_income"])) if data.get("annual_income") not in (None, "") else None,
        is_student=bool(data.get("is_student", False)),
        is_farmer=bool(data.get("is_farmer", False)),
        education_level=sanitize_text(data.get("education_level"), 80) or None,
        consent_given=True,
    )
    db.session.add(member)
    db.session.commit()
    return jsonify({"member": member.to_dict()}), 201


@family_bp.route("/<int:member_id>", methods=["PUT"])
@citizen_or_guest_required
def update_family_member(member_id: int):
    member = FamilyMember.query.filter_by(id=member_id, profile_id=g.profile.id).first()
    if not member:
        return jsonify({"error": "Family member not found."}), 404
    data = request.get_json(silent=True) or {}
    for field in ("relation", "full_name", "gender", "occupation", "disability_status", "education_level"):
        if field in data and data[field] is not None:
            setattr(member, field, sanitize_text(data[field], 150))
    if "age" in data and data["age"] not in (None, ""):
        member.age = int(data["age"])
    if "annual_income" in data and data["annual_income"] not in (None, ""):
        member.annual_income = int(float(data["annual_income"]))
    if "is_student" in data:
        member.is_student = bool(data["is_student"])
    if "is_farmer" in data:
        member.is_farmer = bool(data["is_farmer"])
    db.session.commit()
    return jsonify({"member": member.to_dict()}), 200


@family_bp.route("/<int:member_id>", methods=["DELETE"])
@citizen_or_guest_required
def delete_family_member(member_id: int):
    member = FamilyMember.query.filter_by(id=member_id, profile_id=g.profile.id).first()
    if not member:
        return jsonify({"error": "Family member not found."}), 404
    db.session.delete(member)
    db.session.commit()
    return jsonify({"message": "Family member removed."}), 200


@family_bp.route("/<int:member_id>/recommendations", methods=["GET"])
@citizen_or_guest_required
def family_recommendations(member_id: int):
    member = FamilyMember.query.filter_by(id=member_id, profile_id=g.profile.id).first()
    if not member:
        return jsonify({"error": "Family member not found."}), 404
    lang = g.profile.selected_language or "en"
    results = evaluate_family_member_eligibility(member, g.profile, lang=lang)
    return jsonify({"member": member.to_dict(), "recommendations": results}), 200
