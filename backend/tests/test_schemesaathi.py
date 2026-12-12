"""Comprehensive automated test suite for SchemeSaathi backend APIs, AI, OCR, Eligibility, Admin & Security."""

from datetime import date
import io
import json
import os
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import create_app
from app.document_processing.ocr_service import (
    _available_ocr_languages,
    _configure_tesseract,
    analyze_document,
    detect_document_category,
    extract_structured_fields,
    extract_dates_and_check_expiry,
    extract_text_from_file,
    mask_aadhaar_numbers,
    mask_sensitive_identifiers,
)
from app.document_processing.validation import build_document_validation
from app.extensions import db
from app.models import AdminUser, Scheme, UploadedDocument
from config import TestConfig
from database.seed.schemes_seed import seed_schemes


@pytest.fixture
def app(tmp_path):
    class LocalTestConfig(TestConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    application = create_app(LocalTestConfig)
    with application.app_context():
        db.create_all()
        seed_schemes()
        admin = AdminUser(username="testadmin", email="admin@example.in", role="super_admin")
        admin.set_password("StrongTestPass123!")
        db.session.add(admin)
        db.session.commit()
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


def _create_guest(client, lang="en"):
    res = client.post("/api/auth/guest", json={"language": lang})
    assert res.status_code == 201
    return res.get_json()["token"], res.get_json()["profile"]


def _valid_png_bytes():
    image = Image.new("RGB", (4, 4), "white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _valid_pdf_bytes():
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 18 Tf 50 700 Td (INCOME CERTIFICATE RAMESH KUMAR) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(content)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _text_document_image(path, lines=None):
    lines = lines or (
        "INCOME CERTIFICATE",
        "Applicant: RAMESH KUMAR",
        "Annual Income: Rs 1,20,000",
        "Certificate No: INC-2024-123",
        "Financial Year: 2024-25",
        "Valid till: 31/12/2030",
    )
    line_height = 110
    image = Image.new("RGB", (1800, max(520, len(lines) * line_height + 50)), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 64)
    for index, line in enumerate(lines):
        draw.text((40, 25 + index * line_height), line, fill="black", font=font)
    image.save(path)
    return image


def test_seed_count_and_sources(app):
    with app.app_context():
        central = Scheme.query.filter_by(government_level="Central").count()
        state = Scheme.query.filter_by(government_level="State", state_applicability="Karnataka").count()
        assert central == 20
        assert state == 10
        assert Scheme.query.count() == 30


def test_first_question_english_and_kannada(client):
    token_en, _ = _create_guest(client, "en")
    r_en = client.post(
        "/api/ai/registration/start",
        headers={"Authorization": f"Bearer {token_en}"},
        json={"language": "en"},
    )
    assert r_en.status_code == 200
    d_en = r_en.get_json()
    assert "may I know your name?" in d_en["first_question"]
    assert d_en["speech_lang_code"] == "en-IN"

    token_kn, _ = _create_guest(client, "kn")
    r_kn = client.post(
        "/api/ai/registration/start",
        headers={"Authorization": f"Bearer {token_kn}"},
        json={"language": "kn"},
    )
    assert r_kn.status_code == 200
    d_kn = r_kn.get_json()
    assert "ನಿಮ್ಮ ಹೆಸರೇನು" in d_kn["first_question"]
    assert d_kn["speech_lang_code"] == "kn-IN"


def test_voice_registration_extraction_readback_and_auto_redirect(client):
    token, _ = _create_guest(client, "en")
    headers = {"Authorization": f"Bearer {token}"}
    start = client.post("/api/ai/registration/start", headers=headers, json={"language": "en"}).get_json()
    sk = start["session_key"]

    r1 = client.post(
        "/api/ai/chat",
        headers=headers,
        json={
            "session_key": sk,
            "mode": "registration",
            "language": "en",
            "message": "My name is Ramesh. I am 45 years old. I am a farmer. I live in Karnataka.",
        },
    ).get_json()
    assert r1["profile"]["full_name"] == "Ramesh"
    assert r1["profile"]["age"] == 45
    assert r1["profile"]["occupation"] == "Farmer"
    assert r1["profile"]["state"] == "Karnataka"

    confirm = client.post(
        "/api/profile/confirm",
        headers=headers,
        json={"gender": "Male", "residence_type": "Rural", "annual_family_income": 90000, "ration_card_type": "BPL"},
    )
    assert confirm.status_code == 200
    body = confirm.get_json()
    assert body["redirect_to"] == "/results"
    eligible_codes = {item["scheme"]["scheme_code"] for item in body["eligibility"]["eligible"]}
    assert "CENT-01" in eligible_codes  # PM-KISAN


def test_state_applicability_isolation(client):
    token, _ = _create_guest(client, "en")
    headers = {"Authorization": f"Bearer {token}"}
    res = client.post(
        "/api/profile/confirm",
        headers=headers,
        json={
            "full_name": "Suresh Patil",
            "age": 50,
            "occupation": "Farmer",
            "gender": "Male",
            "state": "Maharashtra",
            "residence_type": "Rural",
            "annual_family_income": 150000,
            "ration_card_type": "BPL",
        },
    ).get_json()

    all_codes = {item["scheme"]["scheme_code"] for item in res["eligibility"]["all_evaluated"]}
    assert "CENT-01" in all_codes
    assert not any(code.startswith("KAR-") for code in all_codes)


def test_extracted_academic_and_residency_fields_are_structured():
    fields = extract_structured_fields(
        "MARKS CARD\nStudent Name: RAVI KUMAR\nClass: 8\n"
        "Overall Percentage: 52.5%\nPercentile: 61.2\n"
        "State: Karnataka\nResidence Type: Rural",
        "Marks Card / Educational Marksheet",
    )

    assert fields["exam_class"] == "8"
    assert fields["percentage"] == "52.5%"
    assert fields["percentile"] == "61.2"
    assert fields["state"] == "Karnataka"
    assert fields["residence_type"] == "Rural"

    ambiguous_residence = extract_structured_fields(
        "INCOME CERTIFICATE\nResidence Type: Rural / Urban",
        "Income Certificate",
    )
    assert "residence_type" not in ambiguous_residence


def test_ocr_document_evidence_is_compared_but_never_changes_eligibility(client, app):
    token, _ = _create_guest(client)
    headers = {"Authorization": f"Bearer {token}"}
    confirmed = client.post(
        "/api/profile/confirm",
        headers=headers,
        json={
            "full_name": "Ravi Kumar",
            "age": 16,
            "occupation": "Student",
            "is_student": True,
            "state": "Karnataka",
            "residence_type": "Rural",
            "annual_family_income": 100000,
        },
    )
    assert confirmed.status_code == 200
    profile = client.get("/api/profile", headers=headers).get_json()["profile"]

    before = client.get("/api/eligibility/evaluate", headers=headers).get_json()["eligibility"]
    before_by_code = {
        item["scheme"]["scheme_code"]: item
        for item in before["all_evaluated"]
    }

    documents = [
        ("income.png", "Income Certificate", {"annual_income": "500000"}),
        ("caste.png", "Caste Certificate", {"social_category": "Other Backward Classes"}),
        (
            "marks.png",
            "Marks Card / Educational Marksheet",
            {"exam_class": "8", "marks": "24/50"},
        ),
        (
            "land.png",
            "Land Record (RTC / Pahani)",
            {"state": "Maharashtra", "residence_type": "Urban"},
        ),
    ]
    with app.app_context():
        db.session.add_all(
            [
                UploadedDocument(
                    profile_id=profile["id"],
                    original_filename=filename,
                    stored_filename=f"ocr-evidence-{index}.png",
                    mime_type="image/png",
                    file_size_bytes=100,
                    document_category=category,
                    extracted_text="OCR test fields",
                    extracted_fields_json=json.dumps(fields),
                    expiry_status="No expiry date detected",
                    profile_match_status="Manual verification required",
                    readiness_status="Needs review",
                    ocr_engine_used="test_fixture",
                )
                for index, (filename, category, fields) in enumerate(documents)
            ]
        )
        db.session.commit()

    after = client.get("/api/eligibility/evaluate", headers=headers).get_json()["eligibility"]
    after_by_code = {
        item["scheme"]["scheme_code"]: item
        for item in after["all_evaluated"]
    }

    nmmss_before = before_by_code["CENT-19"]
    nmmss_after = after_by_code["CENT-19"]
    assert nmmss_before["bucket"] == "eligible"
    assert nmmss_after["bucket"] == nmmss_before["bucket"]
    checks = nmmss_after["document_evidence"]["checks"]
    assert any(
        check["dimension"] == "income" and check["status"] == "above_limit_needs_review"
        for check in checks
    )
    assert any(
        check["dimension"] == "social_category" and check["status"] == "not_named_needs_review"
        for check in checks
    )
    academic_check = next(
        check for check in checks
        if check["dimension"] == "academic"
    )
    assert academic_check["status"] == "below_threshold_needs_review"
    assert academic_check["detected_value"] == "24/50 (48%)"
    assert "never change" in nmmss_after["document_evidence"]["disclaimer"]

    assert after_by_code["KAR-06"]["bucket"] == before_by_code["KAR-06"]["bucket"]
    assert any(
        check["dimension"] == "state_residency"
        and check["status"] == "conflicts_needs_review"
        for check in after_by_code["KAR-06"]["document_evidence"]["checks"]
    )
    assert after_by_code["CENT-04"]["bucket"] == before_by_code["CENT-04"]["bucket"]
    assert any(
        check["dimension"] == "residence_type"
        and check["status"] == "conflicts_needs_review"
        for check in after_by_code["CENT-04"]["document_evidence"]["checks"]
    )


def test_natural_ai_conversation_and_context(client):
    token, _ = _create_guest(client, "en")
    headers = {"Authorization": f"Bearer {token}"}

    for msg in ("Hi", "Hello", "How are you?", "Thank you", "Bye"):
        r = client.post("/api/ai/chat", headers=headers, json={"message": msg, "mode": "assistant"})
        assert r.status_code == 200
        assert len(r.get_json()["reply"]) > 5

    # Context retention: PM-KISAN -> "What are its documents?"
    q1 = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"message": "What is PM-KISAN?", "mode": "assistant"},
    ).get_json()
    sk = q1["session_key"]
    assert "6,000" in q1["reply"]

    q2 = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"session_key": sk, "message": "What are its documents?", "mode": "assistant"},
    ).get_json()
    assert "Land Ownership Record" in q2["reply"] or "Aadhaar" in q2["reply"]


def test_optional_otp_login_and_account_deletion(client):
    req = client.post("/api/auth/otp/request", json={"mobile_number": "9876543210"})
    assert req.status_code == 200
    data = req.get_json()
    assert data["verification_mode"] == "development_only"
    otp_code = data["dev_otp"]

    ver = client.post(
        "/api/auth/otp/verify",
        json={"mobile_number": "9876543210", "otp": otp_code, "consent_to_save": True},
    )
    assert ver.status_code == 200
    token = ver.get_json()["token"]

    del_res = client.delete("/api/auth/account", headers={"Authorization": f"Bearer {token}"})
    assert del_res.status_code == 200


def test_expiry_checker_and_aadhaar_masking():
    expired = extract_dates_and_check_expiry("Valid till: 15/03/2026", today=date(2026, 12, 11))
    assert expired["expiry_status"] == "Expired according to detected date"

    valid = extract_dates_and_check_expiry("Valid till: 31/12/2028", today=date(2026, 12, 11))
    assert valid["expiry_status"] == "Not expired according to detected date"

    masked = mask_aadhaar_numbers("Aadhaar No: 1234 5678 9012")
    assert "1234" not in masked
    assert "9012" in masked


def test_document_isolation_between_citizens(client):
    token1, _ = _create_guest(client, "en")
    token2, _ = _create_guest(client, "en")

    valid_png = _valid_png_bytes()
    up = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token1}"},
        data={"file": (io.BytesIO(valid_png), "income_cert.png")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    doc_id = up.get_json()["document"]["id"]

    other_access = client.get(
        f"/api/documents/{doc_id}/file",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert other_access.status_code == 404


def test_document_validation_reports_missing_fields_and_expiry_review():
    validation = build_document_validation(
        "Income Certificate",
        {"name": None},
        "No expiry date detected",
        readable=True,
    )

    assert validation["readability_status"] == "Readable"
    assert validation["category_status"] == "Identified"
    assert validation["missing_information"] == [
        "Applicant name",
        "Annual income",
        "Certificate number",
    ]
    assert any("No expiry or validity date was recognized" in item for item in validation["findings"])
    assert validation["manual_review_required"] is True
    assert "Not verified by OCR" in validation["authenticity_status"]

    expired = build_document_validation(
        "Income Certificate",
        {"name": "Ramesh", "annual_income": "120000", "certificate_number": "INC-123"},
        "Expired according to detected date",
        readable=True,
    )
    assert "may be expired" in expired["expiry_check"]


def test_unreadable_document_validation_does_not_infer_category():
    validation = build_document_validation(
        "Unreadable document",
        {},
        "Manual verification required",
        readable=False,
    )

    assert validation["readability_status"] == "Unreadable"
    assert validation["category_status"] == "Not identified"
    assert validation["missing_information"] == []
    assert validation["manual_review_required"] is True
    assert validation["validation_status"] == "Manual review required"
    assert "Not verified by OCR" in validation["authenticity_status"]


def test_manual_document_review_is_persisted_idempotently_and_profile_scoped(client):
    token, _ = _create_guest(client)
    other_token, _ = _create_guest(client)
    upload = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        data={"file": (io.BytesIO(_valid_png_bytes()), "supporting-doc.png")},
        content_type="multipart/form-data",
    )
    assert upload.status_code == 201
    document = upload.get_json()["document"]
    assert document["validation"]["manual_review_required"] is True
    assert "Not verified by OCR" in document["validation"]["authenticity_status"]

    other_review = client.post(
        f"/api/documents/{document['id']}/manual-review",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_review.status_code == 404

    headers = {"Authorization": f"Bearer {token}"}
    reviewed = client.post(f"/api/documents/{document['id']}/manual-review", headers=headers)
    assert reviewed.status_code == 200
    reviewed_document = reviewed.get_json()["document"]
    reviewed_at = reviewed_document["validation"]["manual_reviewed_at"]
    assert reviewed_at
    assert reviewed_document["validation"]["manual_review_required"] is False
    assert reviewed_document["validation"]["validation_status"] == (
        "Manual review recorded; findings and authenticity remain unverified"
    )
    assert not any(note.startswith("Manual review recorded at: ") for note in reviewed_document["comparison_notes"])

    repeated = client.post(f"/api/documents/{document['id']}/manual-review", headers=headers)
    assert repeated.status_code == 200
    assert repeated.get_json()["document"]["validation"]["manual_reviewed_at"] == reviewed_at
    listed = client.get("/api/documents", headers=headers).get_json()["documents"][0]
    assert listed["validation"]["manual_reviewed_at"] == reviewed_at


def test_document_upload_returns_analysis_result(client):
    token, _ = _create_guest(client)
    response = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        data={"file": (io.BytesIO(_valid_png_bytes()), "income_cert.png")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 201
    document = response.get_json()["document"]
    assert document["document_category"] == "Unreadable document"
    assert document["extracted_fields"] == {}
    assert document["ocr_engine_used"] != "not_run"
    assert document["comparison_notes"]
    assert document["validation"]["readability_status"] == "Unreadable"
    assert "Not verified by OCR" in document["validation"]["authenticity_status"]
    assert client.get(
        "/api/documents",
        headers={"Authorization": f"Bearer {token}"},
    ).get_json()["documents"][0]["id"] == document["id"]

    pdf_response = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        data={"file": (io.BytesIO(_valid_pdf_bytes()), "supporting-doc.pdf")},
        content_type="multipart/form-data",
    )
    assert pdf_response.status_code == 201
    pdf_document = pdf_response.get_json()["document"]
    assert pdf_document["mime_type"] == "application/pdf"
    assert "income certificate ramesh kumar" in pdf_document["extracted_text_preview"].lower()
    assert pdf_document["ocr_engine_used"] == "pypdf"


def test_image_ocr_extracts_real_text(app, tmp_path):
    image_path = tmp_path / "income_certificate.png"
    _text_document_image(image_path).close()

    with app.app_context():
        if not _configure_tesseract() or "eng" not in _available_ocr_languages():
            pytest.skip("Tesseract with English language data is not installed")
        text, engine, readable, _ = extract_text_from_file(str(image_path), "image/png")

    assert readable
    assert "income certificate" in text.lower()
    assert "ramesh kumar" in text.lower()
    assert "31/12/2030" in text
    assert engine.startswith("tesseract_eng")
    analysis = analyze_document(str(image_path), "image/png")
    assert analysis["document_category"] == "Income Certificate"
    assert analysis["extracted_fields"]["name"] == "RAMESH KUMAR"
    assert analysis["extracted_fields"]["annual_income"] == "1,20,000"
    assert analysis["extracted_fields"]["certificate_number"] == "INC-2024-123"
    assert analysis["extracted_fields"]["financial_year"] == "2024-25"


def test_uploaded_image_response_contains_recognized_text(client, app, tmp_path):
    image_path = tmp_path / "uploaded_certificate.png"
    _text_document_image(image_path).close()
    with app.app_context():
        if not _configure_tesseract() or "eng" not in _available_ocr_languages():
            pytest.skip("Tesseract with English language data is not installed")
    token, _ = _create_guest(client)
    headers = {"Authorization": f"Bearer {token}"}
    profile_response = client.post(
        "/api/profile/confirm",
        headers=headers,
        json={
            "full_name": "Ramesh Kumar",
            "age": 16,
            "occupation": "Student",
            "is_student": True,
            "state": "Karnataka",
            "annual_family_income": 100000,
        },
    )
    assert profile_response.status_code == 200

    with app.app_context():
        scheme = Scheme.query.filter_by(scheme_code="CENT-19").one()
        scheme_document = scheme.documents[0]
        scheme_id = scheme.id
        scheme_document_id = scheme_document.id

    with image_path.open("rb") as image_file:
        response = client.post(
            "/api/documents/upload",
            headers=headers,
            data={
                "file": (image_file, "income-certificate.png"),
                "scheme_id": str(scheme_id),
                "scheme_document_id": str(scheme_document_id),
            },
            content_type="multipart/form-data",
        )

    assert response.status_code == 201
    document = response.get_json()["document"]
    assert document["document_category"] == "Income Certificate"
    assert "income certificate" in document["extracted_text_preview"].lower()
    assert document["ocr_engine_used"].startswith("tesseract_eng")
    assert document["extracted_fields"]["annual_income"] == "1,20,000"
    assert document["validation"]["readability_status"] == "Readable"
    assert document["validation"]["category_status"] == "Identified"
    assert document["validation"]["missing_information"] == []
    assert "Not verified by OCR" in document["validation"]["authenticity_status"]

    checklist = client.get(
        f"/api/documents/checklist/{scheme_id}",
        headers=headers,
    )
    assert checklist.status_code == 200
    checklist_document = next(
        item for item in checklist.get_json()["checklist"]
        if item["id"] == scheme_document_id
    )
    assert checklist_document["uploaded_document_id"] == document["id"]

    saved_documents = client.get("/api/documents", headers=headers)
    assert saved_documents.status_code == 200
    saved_document = next(
        item for item in saved_documents.get_json()["documents"]
        if item["id"] == document["id"]
    )
    assert saved_document["document_category"] == "Income Certificate"
    assert saved_document["extracted_fields"]["annual_income"] == "1,20,000"
    assert saved_document["validation"]["readability_status"] == "Readable"
    assert "Not verified by OCR" in saved_document["validation"]["authenticity_status"]

    eligibility = client.get(
        "/api/eligibility/evaluate",
        headers=headers,
    ).get_json()["eligibility"]
    nmmss = next(
        item for item in eligibility["all_evaluated"]
        if item["scheme"]["scheme_code"] == "CENT-19"
    )
    assert nmmss["bucket"] == "eligible"
    income_check = next(
        check for check in nmmss["document_evidence"]["checks"]
        if check["dimension"] == "income"
    )
    assert income_check["detected_value"] == "1,20,000"
    assert income_check["status"] == "appears_within_limit"


@pytest.mark.parametrize(
    ("lines", "expected_category", "field", "expected_value"),
    [
        (
            ("CASTE CERTIFICATE", "Applicant Name: RAMESH KUMAR", "Caste: VOKKALIGA", "Category: OBC", "Certificate No: C-1024"),
            "Caste Certificate",
            "social_category",
            "Other Backward Classes",
        ),
        (
            ("SSLC MARKS CARD", "Student Name: RAVI KUMAR", "Register No: 1234567", "Board: KSEEB", "Examination Year: 2024", "Percentage: 88.5%", "Marks: 442/500"),
            "Marks Card / Educational Marksheet",
            "register_number",
            "1234567",
        ),
    ],
)
def test_caste_and_marks_card_fields_are_extracted_from_ocr(
    app, tmp_path, lines, expected_category, field, expected_value
):
    with app.app_context():
        if not _configure_tesseract() or "eng" not in _available_ocr_languages():
            pytest.skip("Tesseract with English language data is not installed")
        image_path = tmp_path / "document.png"
        _text_document_image(image_path, lines).close()
        analysis = analyze_document(str(image_path), "image/png")

    assert analysis["document_category"] == expected_category
    assert analysis["extracted_fields"][field] == expected_value


def test_scanned_pdf_upload_extracts_real_text(client, app, tmp_path):
    pdf_path = tmp_path / "scanned_certificate.pdf"
    image = _text_document_image(tmp_path / "certificate.png")
    image.save(pdf_path, format="PDF", resolution=150)
    image.close()

    with app.app_context():
        if not _configure_tesseract() or "eng" not in _available_ocr_languages():
            pytest.skip("Tesseract with English language data is not installed")
    token, _ = _create_guest(client)
    with pdf_path.open("rb") as pdf_file:
        response = client.post(
            "/api/documents/upload",
            headers={"Authorization": f"Bearer {token}"},
            data={"file": (pdf_file, "scanned-certificate.pdf")},
            content_type="multipart/form-data",
        )

    assert response.status_code == 201
    document = response.get_json()["document"]
    assert "income certificate" in document["extracted_text_preview"].lower()
    assert "ramesh kumar" in document["extracted_text_preview"].lower()
    assert document["ocr_engine_used"].startswith("pypdfium2_tesseract_eng")


def test_kannada_ocr_is_selected_when_language_data_exists(app, tmp_path):
    with app.app_context():
        if not _configure_tesseract() or "kan" not in _available_ocr_languages():
            pytest.skip("Tesseract Kannada language data is not installed")

        font_path = next(
            (
                path
                for path in (
                    r"C:\Windows\Fonts\Nirmala.ttc",
                    "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansKannadaUI-Regular.ttf",
                )
                if os.path.isfile(path)
            ),
            None,
        )
        if not font_path:
            pytest.skip("A Kannada-capable test font is not installed")
        image = Image.new("RGB", (1600, 420), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(font_path, 100)
        draw.text((40, 60), "ಆದಾಯ ರಾಮ ಇದು", fill="black", font=font)
        image_path = tmp_path / "kannada_certificate.png"
        image.save(image_path)
        image.close()
        text, engine, readable, _ = extract_text_from_file(str(image_path), "image/png")

    assert readable
    assert "ಆದಾಯ ರಾಮ ಇದು" in text
    assert "tesseract_eng+kan" == engine


@pytest.mark.parametrize(
    ("text", "expected_category"),
    [
        ("ANNUAL INCOME CERTIFICATE", "Income Certificate"),
        ("CASTE CERTIFICATE Scheduled Tribe", "Caste Certificate"),
        ("SSLC MARKS CARD Karnataka Board", "Marks Card / Educational Marksheet"),
        ("UIDAI Aadhaar Card", "Aadhaar Card"),
        ("Ration Card category BPL family", "Ration Card"),
        ("RTC Record of Rights and Tenancy", "Land Record (RTC / Pahani)"),
        ("Disability Certificate UDID medical board", "Disability Certificate / UDID"),
        ("Bank Passbook IFSC account branch", "Bank Passbook"),
        ("Residence Certificate Karnataka Domicile", "Residence Certificate"),
        ("College ID Card Student Identity Card", "College ID Card"),
        ("MGNREGA Job Card Gram Panchayat", "MGNREGA Job Card"),
        ("University Degree Certificate", "General Supporting Document"),
    ],
)
def test_supported_document_categories_use_ocr_text(text, expected_category):
    assert detect_document_category(text) == expected_category


def test_bank_account_masking_and_wrong_document_detection(client, app, tmp_path):
    masked = mask_sensitive_identifiers("Aadhaar: 1234 5678 9012\nAccount No: 98765432101234")
    assert "9876543210" not in masked
    assert "1234" in masked

    with app.app_context():
        if not _configure_tesseract() or "eng" not in _available_ocr_languages():
            pytest.skip("Tesseract with English language data is not installed")
        # Rotated 90-degree Caste Certificate uploaded into an Income/Land slot
        image_path = tmp_path / "rotated_caste.png"
        img = _text_document_image(
            image_path,
            (
                "CASTE CERTIFICATE",
                "Applicant Name: RAMESH KUMAR",
                "Category: SC",
                "Certificate No: CST-2025-88",
            ),
        )
        rotated = img.rotate(90, expand=True)
        rotated.save(image_path)
        rotated.close()
        img.close()

        scheme = Scheme.query.filter_by(scheme_code="CENT-19").one()
        income_doc = next(d for d in scheme.documents if "income" in d.document_name_en.lower())
        scheme_id = scheme.id
        income_doc_id = income_doc.id

    token, _ = _create_guest(client)
    headers = {"Authorization": f"Bearer {token}"}
    with image_path.open("rb") as f:
        up = client.post(
            "/api/documents/upload",
            headers=headers,
            data={
                "file": (f, "rotated-caste.png"),
                "scheme_id": str(scheme_id),
                "scheme_document_id": str(income_doc_id),
            },
            content_type="multipart/form-data",
        )
    assert up.status_code == 201
    doc = up.get_json()["document"]
    assert doc["document_category"] == "Caste Certificate"
    assert doc["validation"]["workflow_status"] == "Wrong Document"
    assert doc["validation"]["category_matches_expected"] is False

    # User corrects extracted fields and syncs to profile
    edited = client.put(
        f"/api/documents/{doc['id']}",
        headers=headers,
        json={"extracted_fields": {"annual_income": "110000", "state": "Karnataka"}},
    )
    assert edited.status_code == 200
    assert edited.get_json()["document"]["extracted_fields"]["annual_income"] == "110000"

    applied = client.post(f"/api/documents/{doc['id']}/apply-to-profile", headers=headers)
    assert applied.status_code == 200
    assert applied.get_json()["profile"]["annual_family_income"] == 110000
    assert applied.get_json()["profile"]["state"] == "Karnataka"


def test_document_upload_rejects_invalid_content_and_oversized_file(client, app):
    token, _ = _create_guest(client)
    headers = {"Authorization": f"Bearer {token}"}

    invalid = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"file": (io.BytesIO(b"not an image"), "fake.png")},
        content_type="multipart/form-data",
    )
    assert invalid.status_code == 400
    assert "content" in invalid.get_json()["error"]

    unsupported = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"file": (io.BytesIO(b"document"), "document.txt")},
        content_type="multipart/form-data",
    )
    assert unsupported.status_code == 400
    assert "Unsupported format" in unsupported.get_json()["error"]

    empty = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"file": (io.BytesIO(b""), "empty.png")},
        content_type="multipart/form-data",
    )
    assert empty.status_code == 400
    assert "empty" in empty.get_json()["error"]

    with app.app_context():
        app.config["MAX_UPLOAD_SIZE_BYTES"] = 1
    oversized = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"file": (io.BytesIO(_valid_png_bytes()), "large.png")},
        content_type="multipart/form-data",
    )
    assert oversized.status_code == 413
    assert "maximum limit" in oversized.get_json()["error"]


def test_document_upload_request_size_error_is_json(client, app):
    token, _ = _create_guest(client)
    with app.app_context():
        app.config["MAX_CONTENT_LENGTH"] = 64

    response = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        data={"file": (io.BytesIO(_valid_png_bytes()), "document.png")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 413
    assert "error" in response.get_json()


def test_native_frontend_origin_is_allowed_for_api(client):
    response = client.options(
        "/api/documents/upload",
        headers={
            "Origin": "https://localhost",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.headers["Access-Control-Allow-Origin"] == "https://localhost"


def test_admin_auth_and_verification_workflow(client):
    # Citizen token cannot access admin endpoints
    guest_tok, _ = _create_guest(client, "en")
    unauth = client.get("/api/admin/dashboard", headers={"Authorization": f"Bearer {guest_tok}"})
    assert unauth.status_code == 401

    login = client.post("/api/admin/login", json={"username": "testadmin", "password": "StrongTestPass123!"})
    assert login.status_code == 200
    admin_tok = login.get_json()["token"]
    ah = {"Authorization": f"Bearer {admin_tok}"}

    dash = client.get("/api/admin/dashboard", headers=ah)
    assert dash.status_code == 200
    assert dash.get_json()["stats"]["total_schemes"] == 30

    # Creating without documents cannot be verified yet
    created_incomplete = client.post(
        "/api/admin/schemes",
        headers=ah,
        json={
            "scheme_code": "TEST-INC",
            "name_en": "Incomplete Scheme",
            "short_description_en": "Short description",
            "government_level": "State",
            "state_applicability": "Karnataka",
            "category": "Education",
            "benefits_en": "₹1,000 grant",
            "official_source_url": "https://karnataka.gov.in/",
        },
    )
    assert created_incomplete.status_code == 201
    inc_id = created_incomplete.get_json()["scheme"]["id"]
    rejected_missing_docs = client.post(f"/api/admin/schemes/{inc_id}/verify", headers=ah, json={"decision": "approve"})
    assert rejected_missing_docs.status_code == 400

    # Complete scheme with official source + document checklist can be verified
    created = client.post(
        "/api/admin/schemes",
        headers=ah,
        json={
            "scheme_code": "TEST-99",
            "name_en": "Test Verification Scheme",
            "short_description_en": "Short description",
            "government_level": "State",
            "state_applicability": "Karnataka",
            "category": "Education",
            "benefits_en": "₹5,000 grant",
            "official_source_url": "https://karnataka.gov.in/",
            "documents": [
                {
                    "document_name_en": "Aadhaar Card",
                    "category": "Identity Proof",
                    "why_required_en": "Identity check",
                    "is_mandatory": True,
                }
            ],
        },
    )
    assert created.status_code == 201
    sid = created.get_json()["scheme"]["id"]
    assert created.get_json()["scheme"]["verification_status"] == "Pending Verification"

    approved = client.post(f"/api/admin/schemes/{sid}/verify", headers=ah, json={"decision": "approve"})
    assert approved.status_code == 200
    assert approved.get_json()["scheme"]["verification_status"] == "Verified"
