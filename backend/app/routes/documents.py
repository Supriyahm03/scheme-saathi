"""Access-controlled document upload, OCR extraction, and checklist readiness routes."""

import json
import os
import secrets
from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request, send_from_directory
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename
from app.document_processing.ocr_service import analyze_document
from app.document_processing.validation import MANUAL_REVIEW_NOTE_PREFIX
from app.extensions import db
from app.models import DocumentChecklistStatus, Scheme, SchemeDocument, UploadedDocument
from app.utils.security import citizen_or_guest_required

documents_bp = Blueprint("documents", __name__, url_prefix="/api/documents")


def _allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def _valid_file_content(file, extension: str) -> bool:
    file.stream.seek(0)
    signature = file.stream.read(1024)
    file.stream.seek(0)

    if extension == "pdf":
        if b"%PDF-" not in signature:
            return False
        try:
            return len(PdfReader(file.stream, strict=False).pages) > 0
        except (PdfReadError, OSError, ValueError, IndexError):
            return False
        finally:
            file.stream.seek(0)

    signatures = {
        "jpg": b"\xff\xd8\xff",
        "jpeg": b"\xff\xd8\xff",
        "png": b"\x89PNG\r\n\x1a\n",
    }
    if not signature.startswith(signatures.get(extension, b"\x00")):
        return False
    try:
        with Image.open(file.stream) as image:
            image.verify()
        return True
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False
    finally:
        file.stream.seek(0)


@documents_bp.route("", methods=["GET"])
@citizen_or_guest_required
def list_documents():
    if not g.profile:
        return jsonify({"documents": []}), 200
    docs = (
        UploadedDocument.query.filter_by(profile_id=g.profile.id)
        .order_by(UploadedDocument.uploaded_at.desc())
        .all()
    )
    return jsonify({"documents": [d.to_dict() for d in docs]}), 200


@documents_bp.route("/upload", methods=["POST"])
@citizen_or_guest_required
def upload_document():
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    if "file" not in request.files:
        return jsonify({"error": "No file part provided."}), 400

    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"error": "Please select a file to upload."}), 400

    if not _allowed_file(file.filename):
        return jsonify({"error": "Unsupported format. Please upload PDF, JPG, JPEG, or PNG."}), 400

    original_name = secure_filename(file.filename) or "document"
    ext = original_name.rsplit(".", 1)[1].lower()
    file.stream.seek(0, os.SEEK_END)
    size_bytes = file.stream.tell()
    file.stream.seek(0)
    if size_bytes == 0:
        return jsonify({"error": "Uploaded file is empty."}), 400
    if size_bytes > current_app.config["MAX_UPLOAD_SIZE_BYTES"]:
        max_mb = current_app.config["MAX_UPLOAD_SIZE_BYTES"] // (1024 * 1024)
        return jsonify({"error": f"File exceeds {max_mb} MB maximum limit."}), 413
    if not _valid_file_content(file, ext):
        return jsonify({"error": "The file content does not match a valid PDF, JPG, or PNG document."}), 400

    scheme_id = request.form.get("scheme_id")
    scheme_document_id = request.form.get("scheme_document_id")
    try:
        scheme_id = int(scheme_id) if scheme_id else None
        scheme_document_id = int(scheme_document_id) if scheme_document_id else None
    except ValueError:
        return jsonify({"error": "Scheme and checklist identifiers must be valid integers."}), 400
    if (scheme_id is None) != (scheme_document_id is None):
        return jsonify({"error": "Both scheme_id and scheme_document_id are required for checklist uploads."}), 400
    scheme_doc = None
    if scheme_id is not None:
        scheme_doc = SchemeDocument.query.filter_by(id=scheme_document_id, scheme_id=scheme_id).first()
        if not scheme_doc:
            return jsonify({"error": "Scheme or checklist document not found."}), 404

    stored_name = f"prof_{g.profile.id}_{secrets.token_hex(12)}.{ext}"

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    save_path = os.path.join(upload_dir, stored_name)
    file.save(save_path)
    mime_type = {
        "pdf": "application/pdf",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
    }[ext]
    analysis = analyze_document(
        file_path=save_path,
        mime_type=mime_type,
        profile=g.profile,
        expected_category=scheme_doc.category if scheme_doc else None,
        expected_document_name=scheme_doc.document_name_en if scheme_doc else None,
    )

    doc = UploadedDocument(
        profile_id=g.profile.id,
        scheme_id=scheme_id,
        scheme_document_id=scheme_document_id,
        original_filename=original_name,
        stored_filename=stored_name,
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        document_category=analysis["document_category"],
        extracted_text=analysis["extracted_text"],
        extracted_fields_json=json.dumps(analysis["extracted_fields"]),
        expiry_date_detected=analysis["expiry_date_detected"],
        expiry_status=analysis["expiry_status"],
        profile_match_status=analysis["profile_match_status"],
        comparison_notes_json=json.dumps(analysis["comparison_notes"]),
        readiness_status=analysis["readiness_status"],
        ocr_engine_used=analysis["ocr_engine_used"],
    )
    try:
        db.session.add(doc)
        db.session.flush()

        if scheme_id and scheme_document_id:
            checklist_row = DocumentChecklistStatus.query.filter_by(
                profile_id=g.profile.id,
                scheme_id=scheme_id,
                scheme_document_id=scheme_document_id,
            ).first()
            if not checklist_row:
                checklist_row = DocumentChecklistStatus(
                    profile_id=g.profile.id,
                    scheme_id=scheme_id,
                    scheme_document_id=scheme_document_id,
                )
                db.session.add(checklist_row)
            checklist_row.status = analysis["readiness_status"]
            checklist_row.uploaded_document_id = doc.id
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        if os.path.isfile(save_path):
            try:
                os.remove(save_path)
            except OSError:
                current_app.logger.exception("Failed to remove uploaded file after database error")
        current_app.logger.exception("Failed to save uploaded document metadata")
        return jsonify({"error": "The document could not be saved. Please try again."}), 500
    return jsonify({"message": "Uploaded successfully.", "document": doc.to_dict()}), 201


@documents_bp.route("/<int:doc_id>", methods=["DELETE"])
@citizen_or_guest_required
def delete_document(doc_id: int):
    doc = UploadedDocument.query.filter_by(id=doc_id, profile_id=g.profile.id).first()
    if not doc:
        return jsonify({"error": "Document not found."}), 404
    file_path = os.path.join(current_app.config["UPLOAD_FOLDER"], doc.stored_filename)
    if os.path.isfile(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass
    DocumentChecklistStatus.query.filter_by(uploaded_document_id=doc.id).update(
        {"uploaded_document_id": None, "status": "Not uploaded"}
    )
    db.session.delete(doc)
    db.session.commit()
    return jsonify({"message": "Document deleted."}), 200


@documents_bp.route("/<int:doc_id>/file", methods=["GET"])
@citizen_or_guest_required
def download_document(doc_id: int):
    """Access-controlled file retrieval: prevents one citizen from accessing another's documents."""
    doc = UploadedDocument.query.filter_by(id=doc_id, profile_id=g.profile.id).first()
    if not doc:
        return jsonify({"error": "Document not found or access denied."}), 404
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], doc.stored_filename, as_attachment=False)


@documents_bp.route("/<int:doc_id>", methods=["PUT", "PATCH"])
@citizen_or_guest_required
def update_document_fields(doc_id: int):
    """Allow user to review and correct extracted OCR fields."""
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    doc = UploadedDocument.query.filter_by(id=doc_id, profile_id=g.profile.id).first()
    if not doc:
        return jsonify({"error": "Document not found."}), 404

    data = request.get_json(silent=True) or {}
    try:
        fields = json.loads(doc.extracted_fields_json or "{}")
    except json.JSONDecodeError:
        fields = {}
    if not isinstance(fields, dict):
        fields = {}

    incoming_fields = data.get("extracted_fields")
    if isinstance(incoming_fields, dict):
        for key, value in incoming_fields.items():
            clean_key = str(key).strip()[:60]
            if not clean_key:
                continue
            if value in (None, ""):
                fields.pop(clean_key, None)
            else:
                fields[clean_key] = str(value).strip()[:200]
        doc.extracted_fields_json = json.dumps(fields)

    if data.get("document_category"):
        doc.document_category = str(data["document_category"]).strip()[:100]

    db.session.commit()
    return jsonify({"document": doc.to_dict()}), 200


@documents_bp.route("/<int:doc_id>/apply-to-profile", methods=["POST"])
@citizen_or_guest_required
def apply_document_to_profile(doc_id: int):
    """Copy user-confirmed extracted fields from document into citizen profile."""
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    doc = UploadedDocument.query.filter_by(id=doc_id, profile_id=g.profile.id).first()
    if not doc:
        return jsonify({"error": "Document not found."}), 404

    try:
        fields = json.loads(doc.extracted_fields_json or "{}")
    except json.JSONDecodeError:
        fields = {}
    if not isinstance(fields, dict):
        fields = {}

    updated_fields = []
    if fields.get("annual_income"):
        digits = "".join(ch for ch in str(fields["annual_income"]) if ch.isdigit())
        if digits:
            g.profile.annual_family_income = int(digits)
            updated_fields.append("annual_family_income")
    if fields.get("state"):
        g.profile.state = str(fields["state"]).strip()[:80]
        updated_fields.append("state")
    if fields.get("district"):
        g.profile.district = str(fields["district"]).strip()[:80]
        updated_fields.append("district")
    if fields.get("residence_type"):
        g.profile.residence_type = str(fields["residence_type"]).strip()[:20]
        updated_fields.append("residence_type")
    if fields.get("ration_card_type"):
        g.profile.ration_card_type = str(fields["ration_card_type"]).strip().upper()[:20]
        updated_fields.append("ration_card_type")
    if fields.get("pin_code"):
        g.profile.pin_code = str(fields["pin_code"]).strip()[:10]
        updated_fields.append("pin_code")
    if fields.get("disability_percentage"):
        pct_digits = "".join(ch for ch in str(fields["disability_percentage"]) if ch.isdigit())
        if pct_digits:
            pct = min(int(pct_digits), 100)
            g.profile.disability_status = "Yes"
            g.profile.disability_percentage = pct
            updated_fields.append("disability_percentage")

    db.session.commit()
    return jsonify({"updated_fields": updated_fields, "profile": g.profile.to_dict()}), 200


@documents_bp.route("/<int:doc_id>/manual-review", methods=["POST"])
@citizen_or_guest_required
def mark_document_manually_reviewed(doc_id: int):
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    doc = UploadedDocument.query.filter_by(id=doc_id, profile_id=g.profile.id).first()
    if not doc:
        return jsonify({"error": "Document not found."}), 404

    try:
        notes = json.loads(doc.comparison_notes_json or "[]")
    except json.JSONDecodeError:
        notes = []
    if not isinstance(notes, list):
        notes = []
    if any(
        isinstance(note, str) and note.startswith(MANUAL_REVIEW_NOTE_PREFIX)
        for note in notes
    ):
        return jsonify({"document": doc.to_dict()}), 200

    notes.append(f"{MANUAL_REVIEW_NOTE_PREFIX}{datetime.now(timezone.utc).isoformat()}")
    doc.comparison_notes_json = json.dumps(notes)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Failed to record manual document review")
        return jsonify({"error": "The manual review could not be saved. Please try again."}), 500
    return jsonify({"document": doc.to_dict()}), 200


@documents_bp.route("/checklist/<int:scheme_id>", methods=["GET"])
@citizen_or_guest_required
def get_scheme_checklist(scheme_id: int):
    scheme = db.session.get(Scheme, scheme_id)
    if not scheme:
        return jsonify({"error": "Scheme not found."}), 404
    lang = request.args.get("language") or g.profile.selected_language or "en"
    statuses = {
        row.scheme_document_id: row
        for row in DocumentChecklistStatus.query.filter_by(profile_id=g.profile.id, scheme_id=scheme_id).all()
    }
    items = []
    ready_count = 0
    for req_doc in scheme.documents:
        st_row = statuses.get(req_doc.id)
        status = st_row.status if st_row else "Not uploaded"
        if status in ("Uploaded", "Not applicable"):
            ready_count += 1
        d = req_doc.to_dict(lang=lang)
        d["upload_status"] = status
        d["uploaded_document_id"] = st_row.uploaded_document_id if st_row else None
        items.append(d)

    total = len(items)
    progress_pct = int(round((ready_count / total) * 100)) if total else 100
    return (
        jsonify(
            {
                "scheme_id": scheme_id,
                "checklist": items,
                "ready_count": ready_count,
                "total_count": total,
                "progress_percentage": progress_pct,
                "disclaimer": "Document preparation status helps you prepare before applying and does not certify official government acceptance.",
            }
        ),
        200,
    )


@documents_bp.route("/checklist/<int:scheme_id>/<int:scheme_doc_id>", methods=["PUT"])
@citizen_or_guest_required
def update_checklist_status(scheme_id: int, scheme_doc_id: int):
    allowed = {"Uploaded", "Not uploaded", "Needs review", "Expired according to detected date", "Not applicable"}
    data = request.get_json(silent=True) or {}
    new_status = data.get("status")
    if new_status not in allowed:
        return jsonify({"error": f"Status must be one of {sorted(allowed)}"}), 400

    req_doc = SchemeDocument.query.filter_by(id=scheme_doc_id, scheme_id=scheme_id).first()
    if not req_doc:
        return jsonify({"error": "Checklist item not found."}), 404

    row = DocumentChecklistStatus.query.filter_by(
        profile_id=g.profile.id, scheme_id=scheme_id, scheme_document_id=scheme_doc_id
    ).first()
    if not row:
        row = DocumentChecklistStatus(
            profile_id=g.profile.id, scheme_id=scheme_id, scheme_document_id=scheme_doc_id
        )
        db.session.add(row)
    row.status = new_status
    db.session.commit()
    return jsonify({"checklist_status": row.to_dict()}), 200
