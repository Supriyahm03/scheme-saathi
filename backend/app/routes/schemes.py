"""Public Verified Schemes, Search, Filter, Details, Document Checklists, and Deadline Guardian routes."""

from flask import Blueprint, jsonify, request
from sqlalchemy import or_
from app.models import Scheme

schemes_bp = Blueprint("schemes", __name__, url_prefix="/api/schemes")


@schemes_bp.route("", methods=["GET"])
def list_schemes():
    """List verified schemes with search, level, state, and category filters."""
    lang = request.args.get("language", "en")
    if lang not in ("en", "kn"):
        lang = "en"

    q = (request.args.get("q") or "").strip()
    level = (request.args.get("level") or "").strip()
    state = (request.args.get("state") or "").strip()
    category = (request.args.get("category") or "").strip()

    query = Scheme.query.filter_by(verification_status="Verified")
    if level in ("Central", "State"):
        query = query.filter_by(government_level=level)
    if state:
        query = query.filter(
            or_(
                Scheme.state_applicability.ilike(f"%{state}%"),
                Scheme.state_applicability == "All India",
            )
        )
    if category:
        query = query.filter(Scheme.category.ilike(f"%{category}%"))
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            or_(
                Scheme.name_en.ilike(like_q),
                Scheme.name_kn.ilike(like_q),
                Scheme.short_description_en.ilike(like_q),
                Scheme.category.ilike(like_q),
                Scheme.benefits_en.ilike(like_q),
            )
        )

    schemes = query.order_by(Scheme.government_level.asc(), Scheme.id.asc()).all()
    categories = sorted({s.category for s in Scheme.query.filter_by(verification_status="Verified").all()})
    return (
        jsonify(
            {
                "schemes": [s.to_dict(lang=lang, include_details=False) for s in schemes],
                "total": len(schemes),
                "categories": categories,
            }
        ),
        200,
    )


@schemes_bp.route("/deadlines", methods=["GET"])
def get_deadlines():
    """Deadline Guardian (Section 25): returns only officially verified deadlines; never invents deadlines."""
    lang = request.args.get("language", "en")
    schemes = Scheme.query.filter_by(verification_status="Verified", current_status="Active").all()
    with_deadline = []
    without_deadline = []
    for s in schemes:
        item = {
            "id": s.id,
            "scheme_code": s.scheme_code,
            "name": s.name_kn if lang == "kn" else s.name_en,
            "government_level": s.government_level,
            "verified_deadline": s.verified_deadline,
            "deadline_notes": s.deadline_notes,
            "official_url": s.official_application_url or s.official_info_url,
            "last_verified_date": s.last_verified_date.isoformat() if s.last_verified_date else None,
        }
        if s.verified_deadline:
            with_deadline.append(item)
        else:
            item["deadline_display"] = (
                "ಪ್ರಸ್ತುತ ದೃಢೀಕೃತ ಕೊನೆಯ ದಿನಾಂಕ ಲಭ್ಯವಿಲ್ಲ"
                if lang == "kn"
                else "No verified deadline currently available."
            )
            without_deadline.append(item)

    return (
        jsonify(
            {
                "upcoming_deadlines": with_deadline,
                "ongoing_without_fixed_deadline": without_deadline,
                "message": (
                    "No verified deadline currently available."
                    if not with_deadline
                    else f"{len(with_deadline)} verified deadline(s) found."
                ),
            }
        ),
        200,
    )


@schemes_bp.route("/<int:scheme_id>", methods=["GET"])
def get_scheme_detail(scheme_id: int):
    lang = request.args.get("language", "en")
    if lang not in ("en", "kn"):
        lang = "en"
    scheme = Scheme.query.get(scheme_id)
    if not scheme or scheme.verification_status != "Verified":
        return jsonify({"error": "Verified scheme not found."}), 404
    return jsonify({"scheme": scheme.to_dict(lang=lang, include_details=True)}), 200


@schemes_bp.route("/<int:scheme_id>/documents", methods=["GET"])
def get_scheme_documents(scheme_id: int):
    lang = request.args.get("language", "en")
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404
    return jsonify({"documents": [d.to_dict(lang=lang) for d in scheme.documents]}), 200


@schemes_bp.route("/<int:scheme_id>/sources", methods=["GET"])
def get_scheme_sources(scheme_id: int):
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404
    return jsonify({"sources": [s.to_dict() for s in scheme.sources]}), 200
