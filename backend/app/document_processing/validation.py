"""Cautious OCR-based document checks; these checks do not establish authenticity."""

MANUAL_REVIEW_NOTE_PREFIX = "Manual review recorded at: "

REQUIRED_FIELDS = {
    "Income Certificate": ("name", "annual_income", "certificate_number"),
    "Caste Certificate": ("name", "social_category", "certificate_number"),
    "Residence Certificate": ("name", "state"),
    "Marks Card / Educational Marksheet": ("name", "register_number", "exam_year"),
    "College ID Card": ("name", "institution"),
    "Aadhaar Card": ("name", "aadhaar_number"),
    "Land Record (RTC / Pahani)": ("survey_number", "village"),
    "Disability Certificate / UDID": ("name",),
    "Bank Passbook": ("ifsc_code",),
    "MGNREGA Job Card": ("name", "job_card_number"),
}

REQUIRED_FIELD_GROUPS = {
    "Marks Card / Educational Marksheet": (("marks", "percentage"),),
    "Ration Card": (("ration_card_type", "ration_card_number"),),
    "Disability Certificate / UDID": (("disability_percentage",),),
}

FIELD_LABELS = {
    "name": "Applicant name",
    "annual_income": "Annual income",
    "certificate_number": "Certificate number",
    "social_category": "Caste category",
    "state": "State",
    "institution": "Institution name",
    "register_number": "Register or roll number",
    "exam_year": "Examination year",
    "aadhaar_number": "Masked Aadhaar number",
    "survey_number": "Survey number",
    "village": "Village",
    "ifsc_code": "IFSC code",
    "marks": "Marks",
    "percentage": "Percentage",
    "ration_card_type": "Ration card type",
    "ration_card_number": "Ration card number",
    "disability_percentage": "Disability percentage",
    "job_card_number": "MGNREGA job card number",
}

EXPIRY_REVIEW_CATEGORIES = {
    "Income Certificate",
    "Caste Certificate",
    "Residence Certificate",
    "Disability Certificate / UDID",
    "College ID Card",
}

ALL_IDENTIFIED_CATEGORIES = set(REQUIRED_FIELDS.keys()) | {"Ration Card"}

EXPECTED_DOC_COMPATIBILITY = {
    "Income Proof": {"Income Certificate", "Ration Card"},
    "Caste Certificate": {"Caste Certificate"},
    "Identity Proof": {"Aadhaar Card", "College ID Card", "Ration Card"},
    "Age Proof": {"Aadhaar Card", "Marks Card / Educational Marksheet"},
    "Address Proof": {"Residence Certificate", "Aadhaar Card", "Ration Card"},
    "Family Proof": {"Ration Card", "Aadhaar Card"},
    "Education Certificate": {"Marks Card / Educational Marksheet", "College ID Card"},
    "Bank Details": {"Bank Passbook"},
    "Land Records": {"Land Record (RTC / Pahani)"},
    "Disability Certificate": {"Disability Certificate / UDID"},
    "Employment Proof": {"MGNREGA Job Card"},
}


def _has_value(value) -> bool:
    return value is not None and bool(str(value).strip())


def _check_category_match(
    detected_category: str,
    expected_category: str | None,
    expected_document_name: str | None,
) -> tuple[bool, str | None]:
    """Compare detected OCR category against the checklist slot's expected document type."""
    if not expected_category and not expected_document_name:
        return True, None
    if detected_category not in ALL_IDENTIFIED_CATEGORIES:
        return True, None

    expected_name_lower = (expected_document_name or "").lower()
    specific_name_expectations = (
        ("income certificate", {"Income Certificate"}),
        ("caste certificate", {"Caste Certificate"}),
        ("residence certificate", {"Residence Certificate", "Aadhaar Card", "Ration Card"}),
        ("domicile", {"Residence Certificate", "Marks Card / Educational Marksheet"}),
        ("marksheet", {"Marks Card / Educational Marksheet"}),
        ("marks card", {"Marks Card / Educational Marksheet"}),
        ("college id", {"College ID Card"}),
        ("bank passbook", {"Bank Passbook"}),
        ("passbook", {"Bank Passbook"}),
        ("disability certificate", {"Disability Certificate / UDID"}),
        ("udid", {"Disability Certificate / UDID"}),
        ("ration card", {"Ration Card"}),
        ("bpl", {"Ration Card", "Income Certificate"}),
        ("mgnrega job card", {"MGNREGA Job Card"}),
        ("job card", {"MGNREGA Job Card"}),
        ("aadhaar", {"Aadhaar Card"}),
        ("land", {"Land Record (RTC / Pahani)"}),
        ("pahani", {"Land Record (RTC / Pahani)"}),
        ("rtc", {"Land Record (RTC / Pahani)"}),
    )
    for token, allowed_set in specific_name_expectations:
        if token in expected_name_lower:
            if detected_category in allowed_set:
                return True, None
            return (
                False,
                f"Uploaded document was identified as '{detected_category}', which does not match expected '{expected_document_name}'.",
            )

    allowed = EXPECTED_DOC_COMPATIBILITY.get(expected_category or "")
    if allowed and detected_category not in allowed:
        return (
            False,
            f"Uploaded document was identified as '{detected_category}', which does not match expected category '{expected_category}'.",
        )
    return True, None


def build_document_validation(
    document_category: str,
    extracted_fields: dict,
    expiry_status: str,
    readable: bool,
    manual_reviewed_at: str | None = None,
    expected_category: str | None = None,
    expected_document_name: str | None = None,
) -> dict:
    """Summarize OCR findings without making an authenticity or acceptance claim."""
    findings = []
    missing_information = []

    category_identified = document_category in ALL_IDENTIFIED_CATEGORIES
    category_matches_expected = True
    mismatch_message = None

    if not readable:
        findings.append("The text was not readable enough for automated validation.")
    elif not category_identified:
        findings.append("Unable to identify this document. Please upload a clear and valid document.")
    else:
        category_matches_expected, mismatch_message = _check_category_match(
            document_category, expected_category, expected_document_name
        )
        if not category_matches_expected and mismatch_message:
            findings.append(mismatch_message)

        fields = extracted_fields if isinstance(extracted_fields, dict) else {}
        missing_information = [
            FIELD_LABELS[field]
            for field in REQUIRED_FIELDS.get(document_category, ())
            if not _has_value(fields.get(field))
        ]
        for field_group in REQUIRED_FIELD_GROUPS.get(document_category, ()):
            if not any(_has_value(fields.get(field)) for field in field_group):
                missing_information.append(" or ".join(FIELD_LABELS[field] for field in field_group))
        if missing_information:
            findings.append(
                "OCR did not recognize expected information: "
                + ", ".join(missing_information)
                + ". Check the source document manually."
            )

    if not readable:
        expiry_check = "Not checked because the document was unreadable."
    elif expiry_status == "Expired according to detected date":
        expiry_check = "A printed date may be expired; verify it and the applicable rules manually."
        findings.append(expiry_check)
    elif expiry_status == "Expiry approaching":
        expiry_check = "A printed date may be approaching; verify it and the applicable rules manually."
        findings.append(expiry_check)
    elif expiry_status == "Expiry date unclear":
        expiry_check = "The printed expiry or validity date was unclear; check it manually."
        findings.append(expiry_check)
    elif expiry_status == "No expiry date detected":
        if document_category in EXPIRY_REVIEW_CATEGORIES:
            expiry_check = "No expiry or validity date was recognized; confirm whether one applies."
            findings.append(expiry_check)
        elif not category_identified:
            expiry_check = "No expiry date was recognized; check the original to determine whether one applies."
            findings.append(expiry_check)
        else:
            expiry_check = "No printed expiry date was recognized; no expiry check was applicable."
    elif expiry_status == "Manual verification required":
        expiry_check = "An expiry check could not be completed; check the source document manually."
        findings.append(expiry_check)
    else:
        expiry_check = expiry_status

    if not readable:
        workflow_status = "Unreadable"
    elif not category_matches_expected:
        workflow_status = "Wrong Document"
    elif expiry_status == "Expired according to detected date":
        workflow_status = "Expired"
    elif missing_information:
        workflow_status = "Missing Information"
    elif not category_identified or findings:
        workflow_status = "Needs Review"
    elif manual_reviewed_at:
        workflow_status = "Validated Against Requirements"
    else:
        workflow_status = "Information Extracted"

    if manual_reviewed_at:
        validation_status = "Manual review recorded; findings and authenticity remain unverified"
    elif findings:
        validation_status = "Manual review required"
    else:
        validation_status = "No listed issues found by OCR; manual authenticity review is still required"

    return {
        "readability_status": "Readable" if readable else "Unreadable",
        "category_status": "Identified" if category_identified else "Not identified",
        "category_matches_expected": category_matches_expected,
        "workflow_status": workflow_status,
        "missing_information": missing_information,
        "expiry_check": expiry_check,
        "findings": findings,
        "validation_status": validation_status,
        "authenticity_status": "Not verified by OCR or automated checks",
        "manual_review_required": manual_reviewed_at is None,
        "manual_review_status": (
            f"Reviewed by user at {manual_reviewed_at}" if manual_reviewed_at else "Pending manual review"
        ),
        "manual_reviewed_at": manual_reviewed_at,
    }
