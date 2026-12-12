"""Real OCR, PDF Text Extraction, Expiry Date Checking, and Profile Consistency Analysis."""

from datetime import date, datetime, timedelta
import os
import re
from PIL import Image, ImageOps, ImageStat
from pypdf import PdfReader
from pypdf.errors import PdfReadError
import pypdfium2 as pdfium
import pytesseract
from flask import current_app, has_app_context
from app.document_processing.validation import build_document_validation

AADHAAR_PATTERN = re.compile(r"\b(\d{4})[\s\-]?(\d{4})[\s\-]?(\d{4})\b")
BANK_ACCOUNT_PATTERN = re.compile(
    r"(?i)(\b(?:a/c|acct|account)\s*(?:no\.?|number|#)?\s*[:#\-]?\s*)(\d{9,18})\b"
)

DATE_PATTERNS = [
    (re.compile(r"\b(\d{2})[/\-.](\d{2})[/\-.](\d{4})\b"), "%d-%m-%Y"),
    (re.compile(r"\b(\d{4})[/\-.](\d{2})[/\-.](\d{2})\b"), "%Y-%m-%d"),
    (re.compile(r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+(\d{4})\b", re.I), "month_name"),
]

EXPIRY_KEYWORDS = (
    "valid till", "valid upto", "valid up to", "valid until",
    "expiry date", "expires on", "expiry", "valid thru", "date of expiry",
)
ISSUE_KEYWORDS = (
    "issue date", "date of issue", "issued on", "dated",
)

DOC_CATEGORY_KEYWORDS = {
    "Income Certificate": ("income certificate", "annual income", "ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ", "ಆದಾಯ ಪ್ರಮಾಣ"),
    "Caste Certificate": ("caste certificate", "ಜಾತಿ ಪ್ರಮಾಣಪತ್ರ", "scheduled caste", "scheduled tribe"),
    "Residence Certificate": (
        "residence certificate", "domicile certificate", "nativity certificate",
        "ವಾಸಸ್ಥಳ ಪ್ರಮಾಣಪತ್ರ", "ನಿವಾಸಿ ಪ್ರಮಾಣಪತ್ರ",
    ),
    "Aadhaar Card": ("aadhaar", "uidai", "unique identification", "ಆಧಾರ್"),
    "Ration Card": ("ration card", "ಪಡಿತರ ಚೀಟಿ", "ahara"),
    "Land Record (RTC / Pahani)": ("pahani", "rtc", "record of rights", "khatauni", "bhoomi", "ಪಹಣಿ"),
    "Disability Certificate / UDID": ("disability", "udid", "unique disability id", "medical board", "ಅಂಗವಿಕಲ"),
    "Bank Passbook": ("bank passbook", "ifsc", "account no", "passbook"),
    "MGNREGA Job Card": ("mgnrega", "job card", "mahatma gandhi national rural employment", "ಉದ್ಯೋಗ ಚೀಟಿ"),
    "College ID Card": ("college id", "student id card", "student identity card", "university id card", "ಕಾಲೇಜು ಗುರುತಿನ ಚೀಟಿ"),
    "Marks Card / Educational Marksheet": (
        "marksheet", "mark sheet", "marks card", "statement of marks", "academic transcript",
        "transcript", "score card", "sslc", "puc", "semester marks", "ಅಂಕಪಟ್ಟಿ",
        "ಅಂಕಗಳ ಪಟ್ಟಿ", "ಮಾರ್ಕ್ಸ್ ಕಾರ್ಡ್",
    ),
}


def mask_aadhaar_numbers(text: str) -> str:
    """Mask any 12-digit Aadhaar-like number in extracted text for privacy safety."""
    return AADHAAR_PATTERN.sub(r"XXXX XXXX \3", text or "")


def mask_bank_account_numbers(text: str) -> str:
    """Mask labeled bank account numbers while keeping the last 4 digits."""
    return BANK_ACCOUNT_PATTERN.sub(
        lambda m: f"{m.group(1)}{'X' * max(len(m.group(2)) - 4, 4)}{m.group(2)[-4:]}",
        text or "",
    )


def mask_sensitive_identifiers(text: str) -> str:
    return mask_bank_account_numbers(mask_aadhaar_numbers(text or ""))


def _tessdata_config() -> str:
    return ""


def _configure_tesseract():
    tessdata_dir = (
        current_app.config.get("TESSDATA_DIR", "")
        if has_app_context()
        else os.getenv("TESSDATA_DIR", "")
    )
    if not tessdata_dir:
        default_td = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "tessdata"))
        if os.path.isdir(default_td):
            tessdata_dir = default_td
    if tessdata_dir and os.path.isdir(tessdata_dir):
        os.environ["TESSDATA_PREFIX"] = tessdata_dir

    cmd = current_app.config.get("TESSERACT_CMD", "") if has_app_context() else os.getenv("TESSERACT_CMD", "")
    if cmd and os.path.isfile(cmd):
        pytesseract.pytesseract.tesseract_cmd = cmd
        return True
    common_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
    ]
    for p in common_paths:
        if os.path.isfile(p):
            pytesseract.pytesseract.tesseract_cmd = p
            return True
    try:
        pytesseract.get_tesseract_version()
        return True
    except (pytesseract.TesseractNotFoundError, OSError):
        return False


def _available_ocr_languages() -> list[str]:
    try:
        installed = set(pytesseract.get_languages(config=_tessdata_config()))
    except (pytesseract.TesseractError, OSError):
        return []
    return [language for language in ("eng", "kan") if language in installed]


def _prepare_image_for_ocr(image: Image.Image) -> Image.Image:
    """Fix EXIF orientation and correct 90/180/270 rotation via Tesseract OSD when possible."""
    oriented = ImageOps.exif_transpose(image)
    if oriented.mode not in ("RGB", "L"):
        oriented = oriented.convert("RGB")
    w, h = oriented.size
    if w >= 300 and h >= 300:
        try:
            osd = pytesseract.image_to_osd(
                oriented,
                config=_tessdata_config(),
                output_type=pytesseract.Output.DICT,
            )
            rotate_deg = int(osd.get("rotate", 0) or 0)
            if rotate_deg in (90, 180, 270):
                oriented = oriented.rotate(-rotate_deg, expand=True)
        except (pytesseract.TesseractError, ValueError, TypeError, OSError):
            pass
    return oriented


def _ocr_image(image: Image.Image, languages: list[str]) -> str:
    prepared = _prepare_image_for_ocr(image)
    cfg = _tessdata_config()
    lang_str = "+".join(languages)
    raw_text = pytesseract.image_to_string(prepared, lang=lang_str, config=cfg).strip()
    if len(raw_text) >= 15:
        return raw_text

    # Retry with grayscale autocontrast + upscaling for faint/unclear scans
    gray = ImageOps.autocontrast(prepared.convert("L"))
    if gray.width < 1200:
        gray = gray.resize((gray.width * 2, gray.height * 2), Image.Resampling.BICUBIC)
    enhanced_text = pytesseract.image_to_string(gray, lang=lang_str, config=cfg).strip()
    return enhanced_text if len(enhanced_text) > len(raw_text) else raw_text


def _assess_image_clarity(image_path: str) -> tuple[bool, str]:
    try:
        with Image.open(image_path) as img:
            w, h = img.size
            gray = img.convert("L")
            stat = ImageStat.Stat(gray)
            mean_brightness = stat.mean[0]
            stddev_contrast = stat.stddev[0]
            if w < 200 or h < 200:
                return False, "Image resolution is too low for reliable reading."
            if mean_brightness < 30:
                return False, "Image appears too dark."
            if stddev_contrast < 12:
                return False, "Image appears blank or has very low contrast."
            return True, "Image clarity acceptable."
    except Exception as exc:
        return False, f"Unable to inspect image: {exc}"


def extract_text_from_file(file_path: str, mime_type: str) -> tuple[str, str, bool, str]:
    """Extract text from PDF or Image.

    Returns: (extracted_text, engine_used, is_readable, readability_note)
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf" or "pdf" in (mime_type or "").lower():
        try:
            reader = PdfReader(file_path)
            pages = reader.pages[:15]
            pages_text = [(page.extract_text() or "").strip() for page in pages]
            scanned_pages = [index for index, text in enumerate(pages_text) if len(text) < 15]
            if not scanned_pages:
                masked = mask_sensitive_identifiers("\n".join(pages_text))
                return masked, "pypdf", True, "PDF text extracted successfully."
            if not _configure_tesseract():
                masked = mask_sensitive_identifiers("\n".join(pages_text))
                return (
                    masked,
                    "pypdf_scanned_no_ocr",
                    False,
                    "PDF contains scanned pages, but the Tesseract OCR engine is not installed.",
                )
            languages = _available_ocr_languages()
            if not languages:
                masked = mask_sensitive_identifiers("\n".join(pages_text))
                return (
                    masked,
                    "pypdf_scanned_no_language",
                    False,
                    "Tesseract is installed, but no supported English or Kannada language data is available.",
                )

            pdf = pdfium.PdfDocument(file_path)
            try:
                for index in scanned_pages:
                    page = pdf[index]
                    bitmap = None
                    try:
                        bitmap = page.render(scale=2)
                        with bitmap.to_pil() as image:
                            pages_text[index] = _ocr_image(image, languages)
                    finally:
                        if bitmap is not None:
                            bitmap.close()
                        page.close()
            finally:
                pdf.close()

            masked = mask_sensitive_identifiers("\n".join(pages_text).strip())
            readable = len(masked) >= 15
            language_label = "+".join(languages)
            note = (
                f"Scanned PDF pages analyzed with Tesseract ({language_label})."
                if readable
                else "Scanned PDF pages were processed, but little text was recognized."
            )
            return masked, f"pypdfium2_tesseract_{language_label}", readable, note
        except (PdfReadError, pdfium.PdfiumError, OSError, ValueError, RuntimeError, pytesseract.TesseractError) as exc:
            return "", "pypdf_error", False, f"Could not read PDF: {exc}"

    # Image processing
    is_clear, clarity_note = _assess_image_clarity(file_path)
    if not is_clear:
        return "", "pillow_quality_check", False, clarity_note

    if not _configure_tesseract():
        return "", "ocr_binary_missing", False, "Tesseract OCR engine is not installed on the server; manual verification required."
    languages = _available_ocr_languages()
    if not languages:
        return "", "ocr_language_data_missing", False, "Tesseract has no supported English or Kannada language data installed."
    try:
        with Image.open(file_path) as img:
            text = _ocr_image(img, languages)
        masked = mask_sensitive_identifiers(text)
        language_label = "+".join(languages)
        if len(masked) >= 10:
            return masked, f"tesseract_{language_label}", True, f"Text extracted with Tesseract ({language_label})."
        return masked, f"tesseract_{language_label}", False, "Document unclear: very little text recognized."
    except (pytesseract.TesseractError, OSError) as exc:
        return "", "tesseract_error", False, f"OCR error: {exc}"


def _parse_date_match(match_obj, fmt: str) -> date | None:
    try:
        if fmt == "%d-%m-%Y":
            d, m, y = int(match_obj.group(1)), int(match_obj.group(2)), int(match_obj.group(3))
            return date(y, m, d)
        if fmt == "%Y-%m-%d":
            y, m, d = int(match_obj.group(1)), int(match_obj.group(2)), int(match_obj.group(3))
            return date(y, m, d)
        if fmt == "month_name":
            day = int(match_obj.group(1))
            mon_str = match_obj.group(2)[:3].title()
            year = int(match_obj.group(3))
            return datetime.strptime(f"{day} {mon_str} {year}", "%d %b %Y").date()
    except ValueError:
        return None
    return None


def extract_dates_and_check_expiry(text: str, today: date | None = None) -> dict:
    """Extract issue & expiry dates from text and compare expiry against current date."""
    ref_today = today or date.today()
    lines = (text or "").splitlines()

    expiry_date: date | None = None
    issue_date: date | None = None
    ambiguous_expiry = False

    for line in lines:
        low = line.lower()
        found_dates = []
        for pat, fmt in DATE_PATTERNS:
            for m in pat.finditer(line):
                parsed = _parse_date_match(m, fmt)
                if parsed and 1940 <= parsed.year <= 2060:
                    found_dates.append(parsed)

        if any(k in low for k in EXPIRY_KEYWORDS):
            if found_dates:
                expiry_date = found_dates[-1]
            else:
                ambiguous_expiry = True
        elif any(k in low for k in ISSUE_KEYWORDS) and found_dates:
            issue_date = found_dates[0]

    if not text or len(text.strip()) < 10:
        return {
            "issue_date": None,
            "expiry_date": None,
            "expiry_status": "Manual verification required",
        }

    if ambiguous_expiry and not expiry_date:
        return {
            "issue_date": issue_date.isoformat() if issue_date else None,
            "expiry_date": None,
            "expiry_status": "Expiry date unclear",
        }

    if not expiry_date:
        return {
            "issue_date": issue_date.isoformat() if issue_date else None,
            "expiry_date": None,
            "expiry_status": "No expiry date detected",
        }

    if expiry_date < ref_today:
        status = "Expired according to detected date"
    elif expiry_date <= ref_today + timedelta(days=30):
        status = "Expiry approaching"
    else:
        status = "Not expired according to detected date"

    return {
        "issue_date": issue_date.isoformat() if issue_date else None,
        "expiry_date": expiry_date.isoformat(),
        "expiry_status": status,
    }


def detect_document_category(text: str) -> str:
    normalized = (text or "").casefold()
    if len(normalized.strip()) < 10:
        return "Unreadable document"
    for category, keywords in DOC_CATEGORY_KEYWORDS.items():
        if any(keyword.casefold() in normalized for keyword in keywords):
            return category
    if re.search(r"\b(?:sc|st|obc)\b", normalized) and "certificate" in normalized:
        return "Caste Certificate"
    if re.search(r"\b(?:bpl|aay|apl)\b", normalized):
        return "Ration Card"
    return "General Supporting Document"


def _extract_labeled_value(text: str, labels: tuple[str, ...]) -> str | None:
    label_pattern = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    match = re.search(rf"(?im)\b(?:{label_pattern})\b\s*[:#-]\s*([^\r\n]+)", text or "")
    if not match:
        return None
    value = match.group(1).strip(" \t.:;-")
    return value or None


def extract_structured_fields(text: str, document_category: str | None = None) -> dict:
    text = mask_sensitive_identifiers(text or "")
    fields = {}
    name = _extract_labeled_value(
        text,
        ("account holder name", "applicant name", "student name", "candidate name", "holder name", "applicant", "name", "ಹೆಸರು"),
    )
    if name:
        fields["name"] = name

    authority = _extract_labeled_value(text, ("issuing authority", "issued by", "authority"))
    if authority:
        fields["issuing_authority"] = authority
    else:
        authority_match = re.search(r"\b(?:tahsildar|uidai|government of [a-z ]+|gram panchayat)\b", text, re.I)
        if authority_match:
            fields["issuing_authority"] = authority_match.group(0).strip().title()

    pin_m = re.search(r"\b(?:pin(?:\s*code)?|postal code)\s*[:#-]?\s*([1-9]\d{5})\b", text, re.I)
    if pin_m:
        fields["pin_code"] = pin_m.group(1)

    state = _extract_labeled_value(text, ("state of residence", "state name", "state"))
    if state:
        fields["state"] = state
    residence = _extract_labeled_value(
        text,
        ("residence type", "residential area", "area type", "residence area", "residence"),
    )
    if residence:
        residence_matches = {
            value.casefold()
            for value in re.findall(r"\b(rural|urban)\b", residence, re.I)
        }
        if len(residence_matches) == 1:
            fields["residence_type"] = next(iter(residence_matches)).title()

    certificate_number = _extract_labeled_value(
        text,
        ("certificate number", "certificate no", "certificate id", "cert no"),
    )
    if certificate_number:
        fields["certificate_number"] = certificate_number

    if document_category == "Income Certificate":
        income_value = _extract_labeled_value(
            text,
            ("annual family income", "annual income", "family income", "income per annum", "income"),
        )
        if income_value:
            amount = re.search(r"(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d{1,2})?)", income_value, re.I)
            if amount:
                fields["annual_income"] = amount.group(1)
        financial_year = _extract_labeled_value(text, ("financial year", "assessment year", "fy"))
        if financial_year:
            year_match = re.search(r"\b((?:19|20)\d{2}\s*[-/]\s*(?:\d{2}|\d{4}))\b", financial_year)
            if year_match:
                fields["financial_year"] = year_match.group(1).replace(" ", "")

    elif document_category == "Caste Certificate":
        category_value = _extract_labeled_value(text, ("caste category", "reservation category", "category"))
        category_match = re.search(r"\b(?:sc|st|obc)\b|scheduled\s+(?:caste|tribe)", category_value or text, re.I)
        if category_match:
            value = category_match.group(0).casefold()
            fields["social_category"] = (
                "Scheduled Caste" if value in ("sc", "scheduled caste")
                else "Scheduled Tribe" if value in ("st", "scheduled tribe")
                else "Other Backward Classes"
            )
        community = _extract_labeled_value(text, ("community", "caste"))
        if community:
            fields["community"] = community

    elif document_category == "Residence Certificate":
        address = _extract_labeled_value(text, ("residential address", "address", "village"))
        if address:
            fields["address"] = address
        district = _extract_labeled_value(text, ("district",))
        if district:
            fields["district"] = district

    elif document_category == "Marks Card / Educational Marksheet":
        class_match = re.search(
            r"\b(?:class|grade|standard)\s*[:#-]?\s*(\d{1,2})(?:st|nd|rd|th)?\b",
            text,
            re.I,
        )
        if class_match:
            fields["exam_class"] = class_match.group(1)

        register_number = _extract_labeled_value(
            text,
            ("registration number", "register number", "register no", "roll number", "roll no", "hall ticket number"),
        )
        if register_number:
            fields["register_number"] = register_number
        board = _extract_labeled_value(text, ("institution", "college", "school", "education board", "board", "university"))
        if board:
            fields["board"] = board
        exam_name = _extract_labeled_value(text, ("examination", "exam", "course"))
        if exam_name:
            fields["examination"] = exam_name
        exam_year = _extract_labeled_value(
            text,
            ("examination year", "exam year", "year of passing", "academic year"),
        )
        if exam_year:
            year_match = re.search(r"\b(?:19|20)\d{2}(?:\s*[-/]\s*(?:\d{2}|\d{4}))?\b", exam_year)
            if year_match:
                fields["exam_year"] = year_match.group(0).replace(" ", "")
        percentage = _extract_labeled_value(text, ("overall percentage", "percentage", "percent"))
        if percentage:
            percent_match = re.search(r"\d{1,3}(?:\.\d{1,2})?\s*%?", percentage)
            if percent_match:
                fields["percentage"] = percent_match.group(0).strip()
        percentile = _extract_labeled_value(text, ("percentile rank", "percentile"))
        if percentile:
            percentile_match = re.search(r"\d{1,3}(?:\.\d{1,2})?", percentile)
            if percentile_match:
                fields["percentile"] = percentile_match.group(0)
        marks = _extract_labeled_value(text, ("marks obtained", "total marks", "marks"))
        if marks:
            marks_match = re.search(r"\d{1,4}\s*(?:/|out of)\s*\d{1,4}", marks, re.I)
            if marks_match:
                fields["marks"] = re.sub(r"\s+", " ", marks_match.group(0))

    elif document_category == "College ID Card":
        institution = _extract_labeled_value(text, ("institution", "college", "university"))
        if institution:
            fields["institution"] = institution
        roll_no = _extract_labeled_value(text, ("student id", "id no", "roll no", "roll number", "usn"))
        if roll_no:
            fields["register_number"] = roll_no
        course = _extract_labeled_value(text, ("course", "branch", "department", "programme"))
        if course:
            fields["course"] = course

    elif document_category == "Aadhaar Card":
        aadhaar = re.search(r"\bX{4}\s+X{4}\s+\d{4}\b", text, re.I)
        if aadhaar:
            fields["aadhaar_number"] = aadhaar.group(0)
        gender = _extract_labeled_value(text, ("gender", "sex"))
        if gender:
            fields["gender"] = gender

    elif document_category == "Ration Card":
        card_type = _extract_labeled_value(text, ("ration card type", "card type", "ration category"))
        type_match = re.search(r"\b(?:bpl|aay|apl)\b", card_type or text, re.I)
        if type_match:
            fields["ration_card_type"] = type_match.group(0).upper()
        card_number = _extract_labeled_value(text, ("ration card number", "ration card no", "card number"))
        if card_number:
            fields["ration_card_number"] = card_number

    elif document_category == "Land Record (RTC / Pahani)":
        for field, labels in (
            ("survey_number", ("survey number", "survey no")),
            ("village", ("village",)),
            ("taluk", ("taluk", "taluka")),
            ("district", ("district",)),
        ):
            value = _extract_labeled_value(text, labels)
            if value:
                fields[field] = value

    elif document_category == "Disability Certificate / UDID":
        percentage = _extract_labeled_value(text, ("disability percentage", "percentage of disability"))
        if percentage:
            percent_match = re.search(r"\d{1,3}\s*%?", percentage)
            if percent_match:
                fields["disability_percentage"] = percent_match.group(0).strip()

    elif document_category == "Bank Passbook":
        bank_name = _extract_labeled_value(text, ("bank name", "bank"))
        if bank_name:
            fields["bank_name"] = bank_name
        account_number = _extract_labeled_value(text, ("account number", "account no", "a/c no"))
        if account_number:
            fields["account_number"] = account_number
        ifsc = re.search(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", text, re.I)
        if ifsc:
            fields["ifsc_code"] = ifsc.group(0).upper()

    elif document_category == "MGNREGA Job Card":
        job_no = _extract_labeled_value(text, ("job card no", "job card number", "card no"))
        if job_no:
            fields["job_card_number"] = job_no
        village = _extract_labeled_value(text, ("village", "gram panchayat", "panchayat"))
        if village:
            fields["village"] = village

    return fields


def analyze_document(
    file_path: str,
    mime_type: str,
    profile=None,
    expected_category: str | None = None,
    expected_document_name: str | None = None,
) -> dict:
    """Full pipeline: OCR/PDF extraction -> category & field extraction -> expiry check -> profile match."""
    text, engine, is_readable, readability_note = extract_text_from_file(file_path, mime_type)
    category = detect_document_category(text) if is_readable else "Unreadable document"
    fields = extract_structured_fields(text, category) if is_readable else {}
    date_info = (
        extract_dates_and_check_expiry(text)
        if is_readable
        else {"issue_date": None, "expiry_date": None, "expiry_status": "Manual verification required"}
    )
    fields.update({k: v for k, v in date_info.items() if k in ("issue_date", "expiry_date") and v})
    validation = build_document_validation(
        document_category=category,
        extracted_fields=fields,
        expiry_status=date_info["expiry_status"],
        readable=is_readable,
        expected_category=expected_category,
        expected_document_name=expected_document_name,
    )

    comparison_notes = [readability_note, *validation["findings"]]

    if not is_readable:
        match_status = "Document unclear" if "unclear" in readability_note.lower() or "dark" in readability_note.lower() or "resolution" in readability_note.lower() else "Manual verification required"
        readiness = "Needs review"
    else:
        match_status = "Manual verification required"
        readiness = "Uploaded"
        if profile:
            mismatches = []
            matches = []
            if profile.full_name and text:
                name_tokens = [tok.lower() for tok in profile.full_name.split() if len(tok) >= 3]
                if name_tokens and any(tok in text.lower() for tok in name_tokens):
                    matches.append("Applicant name appears consistent with profile.")
                elif "name" in fields:
                    mismatches.append(f"Extracted name '{fields['name']}' differs from profile name '{profile.full_name}'.")
            if profile.pin_code and fields.get("pin_code"):
                if profile.pin_code == fields["pin_code"]:
                    matches.append("PIN code matches profile.")
                else:
                    mismatches.append(f"Extracted PIN '{fields['pin_code']}' differs from profile PIN '{profile.pin_code}'.")

            if mismatches:
                match_status = "Details need review"
                readiness = "Needs review"
                comparison_notes.extend(mismatches)
            elif matches:
                match_status = "Details appear to match"
                comparison_notes.extend(matches)
            else:
                match_status = "Manual verification required"
                comparison_notes.append("Automated extraction could not conclusively match profile fields; please review visually.")

    if not validation["category_matches_expected"]:
        readiness = "Needs review"
        match_status = "Details need review"
    elif date_info["expiry_status"] == "Expired according to detected date":
        readiness = "Expired according to detected date"
        comparison_notes.append("Detected expiry date is in the past; obtain a renewed certificate before applying.")
    elif date_info["expiry_status"] == "Expiry approaching":
        comparison_notes.append("Document expiry date is within 30 days.")

    if validation["findings"] and readiness != "Expired according to detected date":
        readiness = "Needs review"

    comparison_notes.append(
        "OCR checks do not verify authenticity or official government acceptance. Review the original document manually."
    )

    return {
        "document_category": category,
        "extracted_text": text,
        "extracted_fields": fields,
        "expiry_date_detected": date_info["expiry_date"],
        "expiry_status": date_info["expiry_status"],
        "profile_match_status": match_status,
        "comparison_notes": comparison_notes,
        "readiness_status": readiness,
        "ocr_engine_used": engine,
        "validation": validation,
    }
