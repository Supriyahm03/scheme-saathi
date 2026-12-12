"""Secure Administrator Dashboard, Scheme Verification Workflow, Source Management, User Management, and Audit Log routes."""

from datetime import date, datetime, timezone
import json
from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import or_
from app.extensions import db
from app.models import (
    AdminUser,
    AuditLog,
    CitizenUser,
    Scheme,
    SchemeDocument,
    SchemeEligibilityRule,
    SchemeSource,
    SchemeVersion,
    SupportRequest,
    UploadedDocument,
)
from app.utils.rate_limit import rate_limit
from app.utils.security import admin_required, create_token, sanitize_text

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _log_audit(action: str, record_type: str, record_id: str | int | None, prev_val=None, new_val=None):
    admin = getattr(g, "admin", None)
    entry = AuditLog(
        admin_id=admin.id if admin else None,
        admin_username=admin.username if admin else "system",
        action=action,
        record_type=record_type,
        record_id=str(record_id) if record_id is not None else None,
        previous_value_json=json.dumps(prev_val) if prev_val is not None else None,
        new_value_json=json.dumps(new_val) if new_val is not None else None,
        ip_address=request.remote_addr,
    )
    db.session.add(entry)


@admin_bp.route("/login", methods=["POST"])
@rate_limit(max_requests=8, window_seconds=60, key_prefix="admin_login")
def admin_login():
    data = request.get_json(silent=True) or {}
    username = sanitize_text(data.get("username", ""), 80)
    password = data.get("password", "")
    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    admin = AdminUser.query.filter_by(username=username).first()
    if not admin or not admin.is_active or not admin.check_password(password):
        return jsonify({"error": "Invalid administrator credentials."}), 401

    admin.last_login_at = _utcnow()
    g.admin = admin
    _log_audit("ADMIN_LOGIN", "AdminUser", admin.id, new_val={"username": admin.username})
    db.session.commit()

    token = create_token(
        {"type": "admin", "admin_id": admin.id, "role": admin.role},
        current_app.config["ADMIN_TOKEN_TTL"],
    )
    return jsonify({"token": token, "admin": admin.to_dict()}), 200


@admin_bp.route("/me", methods=["GET"])
@admin_required()
def admin_me():
    return jsonify({"admin": g.admin.to_dict()}), 200


@admin_bp.route("/dashboard", methods=["GET"])
@admin_required()
def dashboard_stats():
    all_schemes = Scheme.query.all()
    review_days = current_app.config["SCHEME_REVIEW_INTERVAL_DAYS"]
    overdue_days = current_app.config["SCHEME_REVIEW_OVERDUE_DAYS"]

    stats = {
        "total_schemes": len(all_schemes),
        "central_schemes": sum(1 for s in all_schemes if s.government_level == "Central"),
        "karnataka_schemes": sum(1 for s in all_schemes if s.state_applicability == "Karnataka"),
        "active_schemes": sum(1 for s in all_schemes if s.current_status == "Active"),
        "inactive_schemes": sum(1 for s in all_schemes if s.current_status != "Active"),
        "pending_verification": sum(1 for s in all_schemes if s.verification_status == "Pending Verification"),
        "review_due": sum(1 for s in all_schemes if s.compute_maintenance_status(review_days, overdue_days) == "Review Due"),
        "review_overdue": sum(1 for s in all_schemes if s.compute_maintenance_status(review_days, overdue_days) == "Verification Overdue"),
        "total_registered_users": CitizenUser.query.count(),
        "total_documents_processed": UploadedDocument.query.count(),
        "expired_documents_detected": UploadedDocument.query.filter_by(expiry_status="Expired according to detected date").count(),
    }

    recent_updated = [
        s.to_dict(include_details=False)
        for s in Scheme.query.order_by(Scheme.updated_at.desc()).limit(5).all()
    ]
    recent_logs = [
        log.to_dict() for log in AuditLog.query.order_by(AuditLog.created_at.desc()).limit(10).all()
    ]
    return jsonify({"stats": stats, "recently_updated_schemes": recent_updated, "recent_activity": recent_logs}), 200


@admin_bp.route("/schemes", methods=["GET"])
@admin_required()
def admin_list_schemes():
    q = (request.args.get("q") or "").strip()
    filter_type = (request.args.get("filter") or "all").strip().lower()
    sort_by = request.args.get("sort_by", "id")
    sort_dir = request.args.get("sort_dir", "asc")
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 15, type=int), 1), 100)

    query = Scheme.query
    if filter_type == "central":
        query = query.filter_by(government_level="Central")
    elif filter_type == "karnataka":
        query = query.filter_by(state_applicability="Karnataka")
    elif filter_type == "other_states":
        query = query.filter(Scheme.government_level == "State", Scheme.state_applicability != "Karnataka")
    elif filter_type == "active":
        query = query.filter_by(current_status="Active")
    elif filter_type == "inactive":
        query = query.filter(Scheme.current_status != "Active")
    elif filter_type == "pending":
        query = query.filter_by(verification_status="Pending Verification")

    if q:
        like_q = f"%{q}%"
        query = query.filter(
            or_(
                Scheme.scheme_code.ilike(like_q),
                Scheme.name_en.ilike(like_q),
                Scheme.category.ilike(like_q),
                Scheme.state_applicability.ilike(like_q),
            )
        )

    sort_col = getattr(Scheme, sort_by, Scheme.id)
    query = query.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())
    items = query.all()

    if filter_type == "review_overdue":
        items = [s for s in items if s.compute_maintenance_status() in ("Review Due", "Verification Overdue")]

    total = len(items)
    start = (page - 1) * per_page
    paged = items[start : start + per_page]

    return (
        jsonify(
            {
                "schemes": [s.to_dict(include_details=True) for s in paged],
                "total": total,
                "page": page,
                "per_page": per_page,
                "total_pages": max((total + per_page - 1) // per_page, 1),
            }
        ),
        200,
    )


@admin_bp.route("/schemes", methods=["POST"])
@admin_required(roles=["super_admin", "verifier"])
def admin_create_scheme():
    data = request.get_json(silent=True) or {}
    required = ["scheme_code", "name_en", "short_description_en", "government_level", "state_applicability", "category", "benefits_en"]
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    if Scheme.query.filter_by(scheme_code=data["scheme_code"]).first():
        return jsonify({"error": "Scheme code already exists."}), 409

    # New schemes always start as Pending Verification until an official source is verified by admin (Section 16)
    scheme = Scheme(
        scheme_code=sanitize_text(data["scheme_code"], 40),
        name_en=sanitize_text(data["name_en"], 220),
        name_kn=sanitize_text(data.get("name_kn") or data["name_en"], 260),
        short_description_en=data["short_description_en"],
        short_description_kn=data.get("short_description_kn") or data["short_description_en"],
        detailed_description_en=data.get("detailed_description_en") or data["short_description_en"],
        detailed_description_kn=data.get("detailed_description_kn") or data["short_description_en"],
        government_level=data["government_level"],
        state_applicability=data["state_applicability"],
        category=data["category"],
        department_en=data.get("department_en", "Government Department"),
        department_kn=data.get("department_kn") or data.get("department_en", "ಸರ್ಕಾರಿ ಇಲಾಖೆ"),
        target_beneficiaries_en=data.get("target_beneficiaries_en", "Eligible citizens"),
        target_beneficiaries_kn=data.get("target_beneficiaries_kn", "ಅರ್ಹ ನಾಗರಿಕರು"),
        purpose_en=data.get("purpose_en", data["short_description_en"]),
        purpose_kn=data.get("purpose_kn", data.get("short_description_kn") or data["short_description_en"]),
        benefits_en=data["benefits_en"],
        benefits_kn=data.get("benefits_kn") or data["benefits_en"],
        short_benefits_en=sanitize_text(data.get("short_benefits_en") or data["benefits_en"], 300),
        short_benefits_kn=sanitize_text(data.get("short_benefits_kn") or data["benefits_en"], 360),
        application_procedure_en=data.get("application_procedure_en", "Apply via official government portal."),
        application_procedure_kn=data.get("application_procedure_kn", "ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್ ಮೂಲಕ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ."),
        application_mode=data.get("application_mode", "Both"),
        official_application_url=data.get("official_application_url"),
        official_info_url=data.get("official_info_url"),
        official_guideline_url=data.get("official_guideline_url"),
        helpline_info=data.get("helpline_info"),
        verified_deadline=data.get("verified_deadline") or None,
        deadline_notes=data.get("deadline_notes"),
        verification_status="Pending Verification",
        current_status=data.get("current_status", "Active"),
        status_notes=data.get("status_notes"),
        version=1,
    )
    db.session.add(scheme)
    db.session.flush()

    elig = data.get("eligibility") or {}
    db.session.add(
        SchemeEligibilityRule(
            scheme_id=scheme.id,
            min_age=elig.get("min_age"),
            max_age=elig.get("max_age"),
            max_annual_income=elig.get("max_annual_income"),
            allowed_genders_json=json.dumps(elig.get("allowed_genders", [])),
            allowed_occupations_json=json.dumps(elig.get("allowed_occupations", [])),
            allowed_states_json=json.dumps(elig.get("allowed_states", [data["state_applicability"] if data["government_level"] == "State" else "All India"])),
            allowed_residence_types_json=json.dumps(elig.get("allowed_residence_types", [])),
            requires_bpl=bool(elig.get("requires_bpl", False)),
            requires_disability=bool(elig.get("requires_disability", False)),
            min_disability_pct=elig.get("min_disability_pct"),
            requires_student=bool(elig.get("requires_student", False)),
            requires_farmer=bool(elig.get("requires_farmer", False)),
            conditions_text_en=elig.get("conditions_text_en", "As per official guidelines."),
            conditions_text_kn=elig.get("conditions_text_kn", "ಅಧಿಕೃತ ಮಾರ್ಗಸೂಚಿಗಳ ಪ್ರಕಾರ."),
        )
    )

    for doc in data.get("documents", []):
        db.session.add(
            SchemeDocument(
                scheme_id=scheme.id,
                document_name_en=doc["document_name_en"],
                document_name_kn=doc.get("document_name_kn") or doc["document_name_en"],
                category=doc.get("category", "General"),
                why_required_en=doc.get("why_required_en", "Required for verification."),
                why_required_kn=doc.get("why_required_kn", "ಪರಿಶೀಲನೆಗೆ ಅಗತ್ಯ."),
                is_mandatory=bool(doc.get("is_mandatory", True)),
                issuing_authority=doc.get("issuing_authority"),
                can_expire=bool(doc.get("can_expire", False)),
            )
        )

    if data.get("official_source_url") or data.get("official_info_url"):
        db.session.add(
            SchemeSource(
                scheme_id=scheme.id,
                source_name=data.get("official_source_name", "Official Government Portal"),
                source_url=data.get("official_source_url") or data.get("official_info_url"),
                guideline_url=data.get("official_guideline_url"),
                verification_notes=data.get("verification_notes"),
                added_by_admin_id=g.admin.id,
            )
        )

    db.session.add(
        SchemeVersion(
            scheme_id=scheme.id,
            version_number=1,
            snapshot_json=json.dumps({"name_en": scheme.name_en, "benefits_en": scheme.benefits_en}),
            change_summary="Created by admin (Pending Verification)",
            changed_by_admin_id=g.admin.id,
        )
    )
    _log_audit("SCHEME_CREATED", "Scheme", scheme.id, new_val={"scheme_code": scheme.scheme_code, "name_en": scheme.name_en})
    db.session.commit()
    return jsonify({"scheme": scheme.to_dict(include_details=True)}), 201


@admin_bp.route("/schemes/<int:scheme_id>", methods=["PUT"])
@admin_required(roles=["super_admin", "verifier"])
def admin_update_scheme(scheme_id: int):
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404

    prev_snap = {"name_en": scheme.name_en, "benefits_en": scheme.benefits_en, "current_status": scheme.current_status, "verification_status": scheme.verification_status}
    data = request.get_json(silent=True) or {}

    editable = [
        "name_en", "name_kn", "short_description_en", "short_description_kn",
        "detailed_description_en", "detailed_description_kn", "government_level",
        "state_applicability", "category", "department_en", "department_kn",
        "benefits_en", "benefits_kn", "short_benefits_en", "short_benefits_kn",
        "application_procedure_en", "application_procedure_kn", "application_mode",
        "official_application_url", "official_info_url", "official_guideline_url",
        "helpline_info", "verified_deadline", "deadline_notes", "status_notes", "current_status",
    ]
    for field in editable:
        if field in data:
            setattr(scheme, field, data[field])

    if "documents" in data and isinstance(data["documents"], list):
        SchemeDocument.query.filter_by(scheme_id=scheme.id).delete()
        for doc in data["documents"]:
            db.session.add(
                SchemeDocument(
                    scheme_id=scheme.id,
                    document_name_en=doc["document_name_en"],
                    document_name_kn=doc.get("document_name_kn") or doc["document_name_en"],
                    category=doc.get("category", "General"),
                    why_required_en=doc.get("why_required_en", "Required for application."),
                    why_required_kn=doc.get("why_required_kn", "ಅರ್ಜಿ ಸಲ್ಲಿಸಲು ಅಗತ್ಯ."),
                    is_mandatory=bool(doc.get("is_mandatory", True)),
                    issuing_authority=doc.get("issuing_authority"),
                    can_expire=bool(doc.get("can_expire", False)),
                )
            )

    if "eligibility" in data and isinstance(data["eligibility"], dict) and scheme.eligibility_rule:
        e = data["eligibility"]
        r = scheme.eligibility_rule
        for k in ("min_age", "max_age", "max_annual_income", "requires_bpl", "requires_disability", "requires_student", "requires_farmer", "conditions_text_en", "conditions_text_kn"):
            if k in e:
                setattr(r, k, e[k])

    scheme.version += 1
    db.session.add(
        SchemeVersion(
            scheme_id=scheme.id,
            version_number=scheme.version,
            snapshot_json=json.dumps({"name_en": scheme.name_en, "benefits_en": scheme.benefits_en, "current_status": scheme.current_status}),
            change_summary=data.get("change_summary", "Updated by administrator"),
            changed_by_admin_id=g.admin.id,
        )
    )
    _log_audit("SCHEME_UPDATED", "Scheme", scheme.id, prev_val=prev_snap, new_val={"name_en": scheme.name_en, "version": scheme.version})
    db.session.commit()
    return jsonify({"scheme": scheme.to_dict(include_details=True)}), 200


@admin_bp.route("/schemes/<int:scheme_id>/verify", methods=["POST"])
@admin_required(roles=["super_admin", "verifier"])
def admin_verify_scheme(scheme_id: int):
    """Official verification workflow: requires at least one official source URL before publishing."""
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404

    data = request.get_json(silent=True) or {}
    decision = data.get("decision", "approve")  # approve / reject
    notes = sanitize_text(data.get("verification_notes", ""), 500)

    if decision == "reject":
        prev = scheme.verification_status
        scheme.verification_status = "Pending Verification"
        scheme.status_notes = notes or "Returned to Pending Verification by reviewer."
        _log_audit("SCHEME_REJECTED", "Scheme", scheme.id, prev_val=prev, new_val="Pending Verification")
        db.session.commit()
        return jsonify({"scheme": scheme.to_dict(include_details=True)}), 200

    # Check required official source presence
    has_source = bool(scheme.sources) or bool(scheme.official_info_url or scheme.official_application_url)
    if not has_source or not scheme.benefits_en or not scheme.documents:
        return (
            jsonify(
                {
                    "error": "Cannot verify: Scheme must have at least one official government source URL, verified benefits, and document checklist."
                }
            ),
            400,
        )

    prev = scheme.verification_status
    scheme.verification_status = "Verified"
    scheme.last_verified_date = date.today()
    scheme.verified_by_admin_id = g.admin.id
    scheme.verified_by_name = g.admin.username
    if notes:
        scheme.status_notes = notes
    scheme.version += 1

    db.session.add(
        SchemeVersion(
            scheme_id=scheme.id,
            version_number=scheme.version,
            snapshot_json=json.dumps({"verification_status": "Verified", "last_verified_date": scheme.last_verified_date.isoformat()}),
            change_summary=f"Approved & Verified by {g.admin.username}",
            changed_by_admin_id=g.admin.id,
        )
    )
    _log_audit("SCHEME_APPROVED", "Scheme", scheme.id, prev_val=prev, new_val="Verified")
    db.session.commit()
    return jsonify({"scheme": scheme.to_dict(include_details=True)}), 200


@admin_bp.route("/schemes/<int:scheme_id>/status", methods=["POST"])
@admin_required(roles=["super_admin", "verifier"])
def admin_toggle_scheme_status(scheme_id: int):
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404
    data = request.get_json(silent=True) or {}
    new_status = data.get("current_status")
    if new_status not in ("Active", "Inactive", "Discontinued", "Merged", "Renamed"):
        return jsonify({"error": "Invalid scheme status."}), 400
    prev = scheme.current_status
    scheme.current_status = new_status
    if "status_notes" in data:
        scheme.status_notes = data["status_notes"]
    _log_audit("SCHEME_STATUS_CHANGED", "Scheme", scheme.id, prev_val=prev, new_val=new_status)
    db.session.commit()
    return jsonify({"scheme": scheme.to_dict(include_details=False)}), 200


@admin_bp.route("/schemes/<int:scheme_id>", methods=["DELETE"])
@admin_required(roles=["super_admin"])
def admin_delete_scheme(scheme_id: int):
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404
    _log_audit("SCHEME_DELETED", "Scheme", scheme.id, prev_val={"scheme_code": scheme.scheme_code, "name_en": scheme.name_en})
    db.session.delete(scheme)
    db.session.commit()
    return jsonify({"message": "Scheme deleted."}), 200


@admin_bp.route("/schemes/<int:scheme_id>/versions", methods=["GET"])
@admin_required()
def admin_scheme_versions(scheme_id: int):
    versions = SchemeVersion.query.filter_by(scheme_id=scheme_id).order_by(SchemeVersion.version_number.desc()).all()
    return jsonify({"versions": [v.to_dict() for v in versions]}), 200


@admin_bp.route("/schemes/<int:scheme_id>/sources", methods=["POST"])
@admin_required(roles=["super_admin", "verifier"])
def admin_add_source(scheme_id: int):
    scheme = Scheme.query.get(scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404
    data = request.get_json(silent=True) or {}
    if not data.get("source_url"):
        return jsonify({"error": "Official source URL is required."}), 400
    src = SchemeSource(
        scheme_id=scheme.id,
        source_name=data.get("source_name", "Official Source"),
        source_url=data["source_url"],
        guideline_url=data.get("guideline_url"),
        source_priority=data.get("source_priority", "Primary Official"),
        publication_date=data.get("publication_date"),
        is_available=bool(data.get("is_available", True)),
        verification_notes=data.get("verification_notes"),
        added_by_admin_id=g.admin.id,
    )
    db.session.add(src)
    _log_audit("SOURCE_ADDED", "SchemeSource", scheme.id, new_val={"source_url": src.source_url})
    db.session.commit()
    return jsonify({"source": src.to_dict()}), 201


@admin_bp.route("/sources/<int:source_id>", methods=["PUT"])
@admin_required(roles=["super_admin", "verifier"])
def admin_update_source(source_id: int):
    src = SchemeSource.query.get(source_id)
    if not src:
        return jsonify({"error": "Source not found."}), 404
    data = request.get_json(silent=True) or {}
    prev = {"is_available": src.is_available, "source_url": src.source_url}
    if "is_available" in data:
        src.is_available = bool(data["is_available"])
    if "verification_notes" in data:
        src.verification_notes = data["verification_notes"]
    if "publication_date" in data:
        src.publication_date = data["publication_date"]
    src.last_checked_at = _utcnow()
    _log_audit("SOURCE_UPDATED", "SchemeSource", src.id, prev_val=prev, new_val={"is_available": src.is_available})
    db.session.commit()
    return jsonify({"source": src.to_dict()}), 200


@admin_bp.route("/users", methods=["GET"])
@admin_required()
def admin_list_users():
    """Admin can view registered account metadata & status ONLY — never raw Aadhaar or private uploaded documents."""
    users = CitizenUser.query.order_by(CitizenUser.created_at.desc()).all()
    support = SupportRequest.query.order_by(SupportRequest.created_at.desc()).all()
    return jsonify({"users": [u.to_admin_dict() for u in users], "support_requests": [s.to_dict() for s in support]}), 200


@admin_bp.route("/users/<int:user_id>/toggle", methods=["PUT"])
@admin_required(roles=["super_admin"])
def admin_toggle_user(user_id: int):
    user = CitizenUser.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    prev = user.is_active
    user.is_active = not user.is_active
    _log_audit("USER_ACCOUNT_TOGGLED", "CitizenUser", user.id, prev_val=prev, new_val=user.is_active)
    db.session.commit()
    return jsonify({"user": user.to_admin_dict()}), 200


@admin_bp.route("/audit-logs", methods=["GET"])
@admin_required()
def admin_audit_logs():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(100).all()
    return jsonify({"logs": [l.to_dict() for l in logs]}), 200
