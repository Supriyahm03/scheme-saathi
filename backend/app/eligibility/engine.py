"""Deterministic Rule-Based Eligibility Engine, Gap Analyzer & Alternative Recommender."""

import json
import re
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace
from app.models import Scheme

DOCUMENT_EVIDENCE_DISCLAIMER = (
    "OCR-derived document details are unverified and for manual review only. "
    "They never change the profile-based eligibility result."
)


def _norm(val: str | None) -> str:
    return (val or "").strip().lower()


def _document_number(value) -> Decimal | None:
    if value is None:
        return None
    match = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", str(value))
    if not match:
        return None
    try:
        return Decimal(match.group(0).replace(",", ""))
    except InvalidOperation:
        return None


def _academic_percentage(fields: dict) -> tuple[Decimal | None, str | None]:
    raw_percentage = fields.get("percentage")
    percentage = _document_number(raw_percentage)
    if percentage is not None and 0 <= percentage <= 100:
        return percentage, str(raw_percentage)

    raw_marks = fields.get("marks")
    marks_match = re.search(
        r"(\d[\d,]*)\s*(?:/|out\s+of)\s*(\d[\d,]*)",
        str(raw_marks or ""),
        re.IGNORECASE,
    )
    if not marks_match:
        return None, None
    obtained = _document_number(marks_match.group(1))
    maximum = _document_number(marks_match.group(2))
    if obtained is None or maximum is None or maximum <= 0:
        return None, None
    percentage = obtained / maximum * 100
    return percentage, f"{raw_marks} ({percentage.normalize()}%)"


def _category_code(value: str | None) -> str | None:
    normalized = _norm(value)
    if "scheduled caste" in normalized or normalized == "sc":
        return "SC"
    if "scheduled tribe" in normalized or normalized == "st":
        return "ST"
    if "backward class" in normalized or normalized == "obc":
        return "OBC"
    return None


def _mentioned_category_codes(text: str) -> set[str]:
    patterns = {
        "SC": r"\bsc\b|scheduled\s+caste",
        "ST": r"\bst\b|scheduled\s+tribe",
        "OBC": r"\bobc\b|other\s+backward\s+classes",
    }
    return {
        code for code, pattern in patterns.items()
        if re.search(pattern, text, re.IGNORECASE)
    }


def _collect_document_evidence(profile_obj) -> list[dict]:
    """Load readable OCR fields for comparison without treating them as profile facts."""
    records = []
    relevant_fields = {
        "annual_income", "ration_card_type", "social_category", "state",
        "residence_type", "percentage", "percentile", "exam_class",
        "disability_percentage",
    }
    for document in getattr(profile_obj, "documents", ()) or ():
        if getattr(document, "document_category", None) == "Unreadable document":
            continue
        try:
            fields = json.loads(getattr(document, "extracted_fields_json", "{}") or "{}")
        except json.JSONDecodeError:
            continue
        if not isinstance(fields, dict) or not relevant_fields.intersection(fields):
            continue
        records.append({
            "category": document.document_category,
            "filename": document.original_filename,
            "fields": fields,
        })
    return records


def _build_document_evidence(scheme, rule, documents: list[dict]) -> dict:
    checks = []

    def add_check(dimension, document, value, requirement, status, message):
        checks.append({
            "dimension": dimension,
            "document_category": document.get("category") if document else None,
            "document_name": document.get("filename") if document else None,
            "detected_value": value,
            "requirement": requirement,
            "status": status,
            "message": message,
        })

    if rule.max_annual_income is not None:
        income_requirement = (
            rule.income_criteria_text_en
            or f"Annual income at or below ₹{rule.max_annual_income:,}"
        )
        for document in documents:
            if document["category"] != "Income Certificate":
                continue
            income = document["fields"].get("annual_income")
            if income is None:
                continue
            amount = _document_number(income)
            if amount is None or amount < 0:
                add_check(
                    "income", document, str(income), income_requirement, "needs_review",
                    "OCR income could not be compared numerically; verify the certificate manually.",
                )
            elif amount <= rule.max_annual_income:
                add_check(
                    "income", document, str(income), income_requirement, "appears_within_limit",
                    "The OCR-read amount appears within the stored threshold. Verify the period and household scope manually.",
                )
            else:
                add_check(
                    "income", document, str(income), income_requirement, "above_limit_needs_review",
                    "The OCR-read amount appears above the stored threshold. Check the original and household scope; this does not change eligibility.",
                )

    if rule.requires_bpl:
        for document in documents:
            if document["category"] != "Ration Card":
                continue
            card_type = document["fields"].get("ration_card_type")
            if not card_type:
                continue
            normalized_type = _norm(card_type)
            status = "appears_consistent" if normalized_type in ("bpl", "aay") else "needs_review"
            message = (
                "OCR-read card type is consistent with the scheme's BPL/AAY wording; verify the original."
                if status == "appears_consistent"
                else "OCR-read card type does not match the BPL/AAY wording; verify the original and applicable rules. This is not a rejection."
            )
            add_check(
                "ration_category", document, str(card_type), "BPL / AAY household status",
                status, message,
            )

    allowed_states = [
        _norm(state) for state in rule._load_list(rule.allowed_states_json)
        if _norm(state) != "all india"
    ]
    if allowed_states:
        expected_states = ", ".join(rule._load_list(rule.allowed_states_json))
        for document in documents:
            state = document["fields"].get("state")
            if not state:
                continue
            matches = _norm(state) in allowed_states
            add_check(
                "state_residency", document, str(state), expected_states,
                "appears_consistent" if matches else "conflicts_needs_review",
                (
                    "OCR-read state matches a listed scheme state; confirm actual residence manually."
                    if matches
                    else "OCR-read state differs from the listed scheme state; check the original and actual residence. OCR does not determine eligibility."
                ),
            )

    allowed_residences = [
        _norm(value) for value in rule._load_list(rule.allowed_residence_types_json)
    ]
    if allowed_residences:
        expected_residences = ", ".join(rule._load_list(rule.allowed_residence_types_json))
        for document in documents:
            residence = document["fields"].get("residence_type")
            if not residence:
                continue
            matches = _norm(residence) in allowed_residences
            add_check(
                "residence_type", document, str(residence), expected_residences,
                "appears_consistent" if matches else "conflicts_needs_review",
                (
                    "OCR-read residence type matches the listed requirement; confirm it manually."
                    if matches
                    else "OCR-read residence type differs from the listed requirement; check the original and actual residence. OCR does not determine eligibility."
                ),
            )

    rule_text = " ".join(filter(None, (
        rule.conditions_text_en,
        rule.other_conditions_text_en,
        scheme.target_beneficiaries_en,
    )))
    named_categories = _mentioned_category_codes(rule_text)
    caste_documents = [
        document for document in documents
        if document["category"] == "Caste Certificate"
    ]
    if named_categories and caste_documents:
        expected_categories = ", ".join(sorted(named_categories))
        for document in caste_documents:
            category = document["fields"].get("social_category")
            code = _category_code(category)
            if not category:
                add_check(
                    "social_category", document, None, expected_categories, "needs_review",
                    "OCR did not recognize a caste category; check the certificate manually.",
                )
            else:
                status = "mentioned_in_requirement" if code in named_categories else "not_named_needs_review"
                message = (
                    "The OCR-read category is named in scheme text; this does not establish eligibility."
                    if code in named_categories
                    else "The OCR-read category is not named in this scheme text; verify the full official rules. This is not a rejection."
                )
                add_check(
                    "social_category", document, str(category), expected_categories,
                    status, message,
                )

    percentage_requirement = re.search(
        r"(?:≥|>=|at least|minimum(?: of)?)\s*(\d+(?:\.\d+)?)\s*%\s*in\s*class\s*(\d+)"
        r"(?:\s*\(\s*(\d+(?:\.\d+)?)\s*%\s*([^)]+)\))?",
        rule_text,
        re.IGNORECASE,
    )
    percentile_requirement = re.search(
        r"(?:above|greater than|over|>)\s*(\d+(?:\.\d+)?)\s*(?:st|nd|rd|th)?"
        r"\s*percentile(?:\s+in\s+class\s*(\d+))?",
        rule_text,
        re.IGNORECASE,
    )
    is_student_scheme = rule.requires_student or any(
        "student" in _norm(occupation)
        for occupation in rule._load_list(rule.allowed_occupations_json)
    )
    academic_documents = [
        document for document in documents
        if document["category"] == "Marks Card / Educational Marksheet"
    ]
    if is_student_scheme and (percentage_requirement or percentile_requirement):
        if not academic_documents:
            requirement = (
                percentage_requirement.group(0)
                if percentage_requirement
                else percentile_requirement.group(0)
            )
            add_check(
                "academic", None, None, requirement, "no_readable_evidence",
                "No readable marks-card OCR fields are available for this academic requirement.",
            )
        for document in academic_documents:
            fields = document["fields"]
            if percentage_requirement:
                base_score = Decimal(percentage_requirement.group(1))
                required_class = percentage_requirement.group(2)
                special_score = percentage_requirement.group(3)
                special_categories = _mentioned_category_codes(percentage_requirement.group(4) or "")
                exam_class = str(fields.get("exam_class") or "")
                score, detected_score = _academic_percentage(fields)
                requirement = percentage_requirement.group(0)
                if exam_class != required_class or score is None:
                    add_check(
                        "academic", document, detected_score or fields.get("marks"), requirement,
                        "needs_review",
                        "OCR did not provide both the required class and percentage; compare the original marks card manually.",
                    )
                    continue
                detected_categories = {
                    _category_code(caste_doc["fields"].get("social_category"))
                    for caste_doc in caste_documents
                }
                detected_categories.discard(None)
                if special_score and special_categories.intersection(detected_categories):
                    threshold = Decimal(special_score)
                elif special_score and score < base_score and not detected_categories:
                    add_check(
                        "academic", document, detected_score, requirement,
                        "category_needs_review",
                        "The OCR-read score is below the general threshold and the rule mentions a category-specific threshold; verify category and marks manually.",
                    )
                    continue
                else:
                    threshold = base_score
                matches = score >= threshold
                add_check(
                    "academic", document, detected_score, requirement,
                    "appears_to_meet_threshold" if matches else "below_threshold_needs_review",
                    (
                        f"OCR-read score appears to meet the {threshold}% threshold; verify the class, category and original marks card."
                        if matches
                        else "The OCR-read score appears below the stated threshold; check the class, category and original marks card. This is not a rejection."
                    ),
                )
            elif percentile_requirement:
                required_class = percentile_requirement.group(2)
                exam_class = str(fields.get("exam_class") or "")
                score = _document_number(fields.get("percentile"))
                threshold = Decimal(percentile_requirement.group(1))
                requirement = percentile_requirement.group(0)
                if (
                    (required_class and exam_class != required_class)
                    or score is None
                    or not 0 <= score <= 100
                ):
                    add_check(
                        "academic", document, fields.get("percentile"), requirement,
                        "needs_review",
                        "OCR did not provide the required class and percentile; compare the original marks card manually.",
                    )
                    continue
                matches = score > threshold
                add_check(
                    "academic", document, str(fields["percentile"]), requirement,
                    "appears_to_meet_threshold" if matches else "below_threshold_needs_review",
                    (
                        f"OCR-read percentile appears above {threshold}; verify the class and original marks card."
                        if matches
                        else "The OCR-read percentile does not appear above the stated threshold; verify the original and applicable rules. This is not a rejection."
                    ),
                )

    if rule.requires_disability:
        dis_docs = [
            document for document in documents
            if document["category"] == "Disability Certificate / UDID"
        ]
        for document in dis_docs:
            pct_val = document["fields"].get("disability_percentage")
            if pct_val is None:
                continue
            pct_num = _document_number(pct_val)
            min_pct = rule.min_disability_pct or 40
            if pct_num is None:
                add_check(
                    "disability", document, str(pct_val), f"Disability >= {min_pct}%", "needs_review",
                    "OCR disability percentage could not be compared numerically; verify the certificate manually.",
                )
            elif pct_num >= min_pct:
                add_check(
                    "disability", document, str(pct_val), f"Disability >= {min_pct}%", "appears_consistent",
                    "OCR-read disability percentage appears to meet the listed threshold; verify the original UDID/certificate.",
                )
            else:
                add_check(
                    "disability", document, str(pct_val), f"Disability >= {min_pct}%", "below_threshold_needs_review",
                    "OCR-read disability percentage appears below the stated threshold; verify the original certificate manually. This is not a rejection.",
                )

    return {
        "checks": checks,
        "disclaimer": DOCUMENT_EVIDENCE_DISCLAIMER,
    }


def _matches_occupation(profile_occ: str, is_farmer: bool | None, is_student: bool | None, allowed: list[str]) -> str:
    """Return 'pass', 'fail', or 'missing'."""
    if not allowed:
        return "pass"
    occ = _norm(profile_occ)
    if not occ and not is_farmer and not is_student:
        return "missing"

    allowed_l = [a.lower() for a in allowed]
    if is_farmer and any(k in allowed_l for k in ("farmer", "agriculture", "cultivator")):
        return "pass"
    if is_student and "student" in allowed_l:
        return "pass"
    for a in allowed_l:
        if a in occ or occ in a:
            return "pass"
    # Special case: Yuva Nidhi allows unemployed/graduate/job seeker
    if "unemployed" in allowed_l and ("unemployed" in occ or "job" in occ or "graduate" in occ):
        return "pass"
    return "fail"


def evaluate_single_scheme(
    profile_obj,
    scheme: Scheme,
    lang: str = "en",
    document_evidence_docs: list[dict] | None = None,
) -> dict:
    """Evaluate one verified scheme deterministically against a citizen or family profile."""
    rule = scheme.eligibility_rule
    use_kn = lang == "kn"
    document_evidence_docs = (
        _collect_document_evidence(profile_obj)
        if document_evidence_docs is None
        else document_evidence_docs
    )
    satisfied = []
    not_satisfied = []
    missing = []
    gaps = []

    if not rule:
        return {
            "scheme": scheme.to_dict(lang=lang, include_details=False),
            "bucket": "potentially_eligible",
            "status": "Potentially eligible - additional verification required",
            "conditions_satisfied": [],
            "conditions_not_satisfied": [],
            "missing_information": ["Detailed rules"],
            "explanation": "Manual verification of official guidelines required.",
            "gap_analysis": [],
            "document_evidence": {
                "checks": [],
                "disclaimer": DOCUMENT_EVIDENCE_DISCLAIMER,
            },
            "disclaimer": "Preliminary check only; SchemeSaathi does not guarantee government approval.",
        }

    # 1. State applicability (Strict!)
    allowed_states = [s.lower() for s in rule._load_list(rule.allowed_states_json)]
    user_state = _norm(getattr(profile_obj, "state", None))
    if allowed_states and "all india" not in allowed_states:
        if not user_state:
            missing.append("State of residence")
            gaps.append({
                "requirement": f"Resident of {', '.join(rule._load_list(rule.allowed_states_json))}",
                "citizen_value": "Not provided",
                "result": "Missing",
                "explanation": "Please provide your state to confirm state-level applicability.",
                "verification_needed": True,
            })
        elif user_state not in allowed_states:
            not_satisfied.append(f"Applicable only in {', '.join(rule._load_list(rule.allowed_states_json))}")
            gaps.append({
                "requirement": f"Resident of {', '.join(rule._load_list(rule.allowed_states_json))}",
                "citizen_value": getattr(profile_obj, "state", ""),
                "result": "Not satisfied",
                "explanation": f"This state scheme applies only to {scheme.state_applicability}.",
                "verification_needed": False,
            })
        else:
            satisfied.append(f"Resident of {scheme.state_applicability}")
    else:
        satisfied.append("Available across India (Central Scheme)")

    # 2. Age check
    age = getattr(profile_obj, "age", None)
    if rule.min_age is not None or rule.max_age is not None:
        age_req = f"{rule.min_age or 0}–{rule.max_age or 'above'} years"
        if age is None:
            missing.append("Age")
            gaps.append({
                "requirement": f"Age ({age_req})",
                "citizen_value": "Not provided",
                "result": "Missing",
                "explanation": "Age is needed to verify age bracket.",
                "verification_needed": True,
            })
        else:
            ok_min = rule.min_age is None or age >= rule.min_age
            ok_max = rule.max_age is None or age <= rule.max_age
            if ok_min and ok_max:
                satisfied.append(f"Age {age} meets requirement ({age_req})")
            else:
                not_satisfied.append(f"Age {age} is outside required range ({age_req})")
                gaps.append({
                    "requirement": f"Age ({age_req})",
                    "citizen_value": f"{age} years",
                    "result": "Not satisfied",
                    "explanation": f"Scheme requires age {age_req}.",
                    "verification_needed": False,
                })

    # 3. Gender check
    allowed_genders = [g.lower() for g in rule._load_list(rule.allowed_genders_json)]
    user_gender = _norm(getattr(profile_obj, "gender", None))
    if allowed_genders:
        if not user_gender:
            missing.append("Gender")
            gaps.append({
                "requirement": f"Gender: {', '.join(allowed_genders).title()}",
                "citizen_value": "Not provided",
                "result": "Missing",
                "explanation": "Gender is required for this scheme.",
                "verification_needed": True,
            })
        elif user_gender in allowed_genders or (user_gender == "other" and "transgender" in allowed_genders):
            satisfied.append(f"Gender ({getattr(profile_obj, 'gender', '')}) matches")
        else:
            not_satisfied.append(f"Scheme is for {', '.join(allowed_genders).title()} applicants")
            gaps.append({
                "requirement": f"Gender: {', '.join(allowed_genders).title()}",
                "citizen_value": getattr(profile_obj, "gender", ""),
                "result": "Not satisfied",
                "explanation": f"Restricted to {', '.join(allowed_genders).title()} beneficiaries.",
                "verification_needed": False,
            })

    # 4. Income / BPL check
    income = getattr(profile_obj, "annual_family_income", None)
    ration = _norm(getattr(profile_obj, "ration_card_type", None))
    if rule.max_annual_income is not None or rule.requires_bpl:
        if income is None and not ration:
            missing.append("Annual family income / BPL status")
            gaps.append({
                "requirement": rule.income_criteria_text_en or "Income / BPL criteria",
                "citizen_value": "Not provided",
                "result": "Missing",
                "explanation": "Annual income or ration card type helps verify economic eligibility.",
                "verification_needed": True,
            })
        else:
            if rule.max_annual_income is not None and income is not None:
                if income <= rule.max_annual_income:
                    satisfied.append(f"Annual income ₹{income:,} is within limit (≤ ₹{rule.max_annual_income:,})")
                else:
                    not_satisfied.append(f"Annual income ₹{income:,} exceeds limit of ₹{rule.max_annual_income:,}")
                    gaps.append({
                        "requirement": f"Annual income ≤ ₹{rule.max_annual_income:,}",
                        "citizen_value": f"₹{income:,}",
                        "result": "Not satisfied",
                        "explanation": "Reported family income is above the official threshold.",
                        "verification_needed": False,
                    })
            if rule.requires_bpl:
                if ration in ("bpl", "aay"):
                    satisfied.append(f"{ration.upper()} ration card holder")
                elif ration == "apl" and (income is None or income > (rule.max_annual_income or 120000)):
                    not_satisfied.append("Requires BPL / Antyodaya (AAY) or SECC-deprived household status")
                    gaps.append({
                        "requirement": "BPL / AAY / SECC-deprived household",
                        "citizen_value": f"APL card (Income: {income if income is not None else 'N/A'})",
                        "result": "Not satisfied",
                        "explanation": "Official rules prioritize BPL / AAY / SECC-listed households.",
                        "verification_needed": True,
                    })
                elif income is not None and income <= (rule.max_annual_income or 120000):
                    satisfied.append("Low-income threshold consistent with BPL/EWS guidelines (subject to official card verification)")
                elif not ration:
                    missing.append("BPL / Ration card type")

    # 5. Occupation / Farmer / Student check
    allowed_occ = rule._load_list(rule.allowed_occupations_json)
    occ_val = getattr(profile_obj, "occupation", None)
    is_farmer = getattr(profile_obj, "is_farmer", None)
    is_student = getattr(profile_obj, "is_student", None)

    if rule.requires_farmer:
        if is_farmer or "farmer" in _norm(occ_val) or "agri" in _norm(occ_val):
            satisfied.append("Farmer / Cultivator occupation matches")
        elif not occ_val and is_farmer is None:
            missing.append("Occupation (Farmer status)")
        else:
            not_satisfied.append("Requires Farmer / Cultivator occupation")
            gaps.append({
                "requirement": "Farmer / Cultivator",
                "citizen_value": occ_val or "Not a farmer",
                "result": "Not satisfied",
                "explanation": "This scheme is specifically for farmers.",
                "verification_needed": False,
            })
    elif rule.requires_student:
        if is_student or "student" in _norm(occ_val):
            satisfied.append("Student status matches")
        elif not occ_val and is_student is None:
            missing.append("Student status")
        else:
            not_satisfied.append("Requires active Student enrollment")
            gaps.append({
                "requirement": "Active Student",
                "citizen_value": occ_val or "Not a student",
                "result": "Not satisfied",
                "explanation": "This scholarship is meant for enrolled students.",
                "verification_needed": False,
            })
    elif allowed_occ:
        occ_res = _matches_occupation(occ_val, is_farmer, is_student, allowed_occ)
        if occ_res == "pass":
            satisfied.append(f"Occupation ({occ_val}) matches scheme target group")
        elif occ_res == "missing":
            missing.append("Occupation")
        else:
            not_satisfied.append(f"Requires occupation in: {', '.join(allowed_occ).title()}")
            gaps.append({
                "requirement": f"Occupation: {', '.join(allowed_occ).title()}",
                "citizen_value": occ_val or "Not provided",
                "result": "Not satisfied",
                "explanation": f"Targeted at {', '.join(allowed_occ)} beneficiaries.",
                "verification_needed": False,
            })

    # 6. Residence type (Rural / Urban)
    allowed_res = [r.lower() for r in rule._load_list(rule.allowed_residence_types_json)]
    user_res = _norm(getattr(profile_obj, "residence_type", None))
    if allowed_res:
        if not user_res:
            missing.append("Rural/Urban residence type")
            gaps.append({
                "requirement": f"Residence area: {', '.join(allowed_res).title()}",
                "citizen_value": "Not provided",
                "result": "Missing",
                "explanation": "Specify whether you reside in a rural or urban area.",
                "verification_needed": True,
            })
        elif user_res in allowed_res:
            satisfied.append(f"{user_res.title()} residence area matches")
        else:
            not_satisfied.append(f"Scheme applies only to {', '.join(allowed_res).title()} areas")
            gaps.append({
                "requirement": f"Residence area: {', '.join(allowed_res).title()}",
                "citizen_value": user_res.title(),
                "result": "Not satisfied",
                "explanation": f"Restricted to {', '.join(allowed_res)} households.",
                "verification_needed": False,
            })

    # 7. Disability check
    if rule.requires_disability:
        dis_status = _norm(getattr(profile_obj, "disability_status", None))
        dis_pct = getattr(profile_obj, "disability_percentage", None)
        if not dis_status or dis_status == "prefer not to disclose":
            missing.append("Disability status / percentage")
            gaps.append({
                "requirement": f"Disability ≥ {rule.min_disability_pct or 40}%",
                "citizen_value": getattr(profile_obj, "disability_status", None) or "Not disclosed",
                "result": "Missing",
                "explanation": "Disability percentage certificate is required if applying for this pension.",
                "verification_needed": True,
            })
        elif dis_status == "yes":
            if rule.min_disability_pct and dis_pct is not None:
                if dis_pct >= rule.min_disability_pct:
                    satisfied.append(f"Disability {dis_pct}% meets ≥{rule.min_disability_pct}% requirement")
                else:
                    not_satisfied.append(f"Requires ≥{rule.min_disability_pct}% severe disability (reported {dis_pct}%)")
                    gaps.append({
                        "requirement": f"Disability ≥ {rule.min_disability_pct}%",
                        "citizen_value": f"{dis_pct}%",
                        "result": "Not satisfied",
                        "explanation": f"IGNDPS centrally requires ≥{rule.min_disability_pct}% disability.",
                        "verification_needed": False,
                    })
            else:
                satisfied.append("Disability reported (percentage certificate required for verification)")
                missing.append("Disability percentage (≥80%)")
        else:
            not_satisfied.append("Requires certified disability")
            gaps.append({
                "requirement": f"Certified disability ≥ {rule.min_disability_pct or 40}%",
                "citizen_value": "None",
                "result": "Not satisfied",
                "explanation": "Only applicable to persons with qualifying disabilities.",
                "verification_needed": False,
            })

    # 8. Special conditions (pregnant/lactating, widow/unmarried/divorced)
    if rule.requires_pregnant_or_lactating:
        preg = getattr(profile_obj, "is_pregnant_or_lactating", None)
        if preg is True:
            satisfied.append("Maternal / child nutrition category applies")
        elif preg is False:
            not_satisfied.append("Applicable to pregnant women, lactating mothers, or young children")
        else:
            missing.append("Pregnancy / lactating mother status (additional verification)")

    if rule.requires_unmarried_or_widow_or_divorced:
        marital = _norm(getattr(profile_obj, "marital_status", None))
        if not marital:
            missing.append(f"Marital status ({rule.requires_unmarried_or_widow_or_divorced.replace('_', ' ')})")
        elif rule.requires_unmarried_or_widow_or_divorced == "widow" and "widow" in marital:
            satisfied.append("Widow status matches")
        elif rule.requires_unmarried_or_widow_or_divorced == "unmarried_or_divorced" and any(k in marital for k in ("unmarried", "single", "divorced", "separated")):
            satisfied.append("Marital status matches")
        else:
            not_satisfied.append("Specific marital status condition not met")

    # Determine final bucket
    if not_satisfied:
        bucket = "not_eligible"
        status_label = (
            "ಲಭ್ಯವಿರುವ ಮಾಹಿತಿಯ ಪ್ರಕಾರ ಅರ್ಹರಲ್ಲ"
            if use_kn
            else "Not eligible based on available information"
        )
        explanation = "; ".join(not_satisfied)
    elif missing:
        bucket = "potentially_eligible"
        status_label = (
            "ಸಂಭಾವ್ಯ ಅರ್ಹರು - ಹೆಚ್ಚುವರಿ ಪರಿಶೀಲನೆ ಅಗತ್ಯ"
            if use_kn
            else "Potentially eligible - additional verification required"
        )
        explanation = (
            f"Matches key criteria ({'; '.join(satisfied[:2])}). Missing/to verify: {', '.join(missing)}."
            if not use_kn
            else f"ಪ್ರಮುಖ ಮಾನದಂಡಗಳಿಗೆ ಹೊಂದಿಕೆಯಾಗುತ್ತದೆ. ಹೆಚ್ಚುವರಿ ಮಾಹಿತಿ/ದೃಢೀಕರಣ ಬೇಕು: {', '.join(missing)}."
        )
    else:
        bucket = "eligible"
        status_label = (
            "ಲಭ್ಯವಿರುವ ಮಾಹಿತಿಯ ಪ್ರಕಾರ ಅರ್ಹರು"
            if use_kn
            else "Eligible based on available information"
        )
        explanation = (
            f"Matches your profile: {'; '.join(satisfied[:3])}."
            if not use_kn
            else f"ನಿಮ್ಮ ಪ್ರೊಫೈಲ್‌ಗೆ ಹೊಂದಿಕೆಯಾಗುತ್ತದೆ: {'; '.join(satisfied[:3])}."
        )

    return {
        "scheme": scheme.to_dict(lang=lang, include_details=False),
        "bucket": bucket,
        "status": status_label,
        "conditions_satisfied": satisfied,
        "conditions_not_satisfied": not_satisfied,
        "missing_information": missing,
        "explanation": explanation,
        "gap_analysis": gaps,
        "document_evidence": _build_document_evidence(scheme, rule, document_evidence_docs),
        "official_source": scheme.official_info_url or scheme.official_application_url,
        "last_verified_date": scheme.last_verified_date.isoformat() if scheme.last_verified_date else None,
        "disclaimer": "Preliminary check based on verified scheme rules; SchemeSaathi does not guarantee official government approval.",
    }


def evaluate_profile_eligibility(profile_obj, lang: str = "en", target_scheme_id: int | None = None) -> dict:
    """Evaluate all Verified & Active schemes (filtering out out-of-state state schemes from recommendations)."""
    query = Scheme.query.filter_by(verification_status="Verified", current_status="Active")
    if target_scheme_id:
        query = query.filter_by(id=target_scheme_id)
    schemes = query.order_by(Scheme.government_level.asc(), Scheme.id.asc()).all()

    eligible = []
    potentially_eligible = []
    more_info_required = []
    not_eligible = []
    all_evaluated = []
    document_evidence_docs = _collect_document_evidence(profile_obj)

    user_state = _norm(getattr(profile_obj, "state", None))

    for scheme in schemes:
        # Strict State applicability: never recommend a Karnataka-only scheme to a user outside Karnataka
        if (
            not target_scheme_id
            and scheme.government_level == "State"
            and user_state
            and _norm(scheme.state_applicability) != user_state
        ):
            continue

        res = evaluate_single_scheme(
            profile_obj,
            scheme,
            lang=lang,
            document_evidence_docs=document_evidence_docs,
        )
        all_evaluated.append(res)
        if res["bucket"] == "eligible":
            eligible.append(res)
        elif res["bucket"] == "potentially_eligible":
            if len(res["missing_information"]) >= 2 and not res["conditions_satisfied"]:
                more_info_required.append(res)
            else:
                potentially_eligible.append(res)
        else:
            not_eligible.append(res)

    return {
        "eligible": eligible,
        "potentially_eligible": potentially_eligible,
        "more_information_required": more_info_required,
        "not_eligible": not_eligible,
        "all_evaluated": all_evaluated,
        "counts": {
            "eligible": len(eligible),
            "potentially_eligible": len(potentially_eligible),
            "more_information_required": len(more_info_required),
            "not_eligible": len(not_eligible),
            "total_checked": len(all_evaluated),
        },
        "disclaimer": "Results use deterministic rules from verified government sources. Final approval rests with the respective government department.",
    }


def find_alternative_schemes(profile_obj, excluded_scheme_id: int, lang: str = "en") -> list[dict]:
    """Recommend relevant verified alternatives when a citizen does not qualify for a scheme (Section 20)."""
    eval_res = evaluate_profile_eligibility(profile_obj, lang=lang)
    candidates = eval_res["eligible"] + eval_res["potentially_eligible"]
    alternatives = [c for c in candidates if c["scheme"]["id"] != excluded_scheme_id]
    return alternatives[:6]


def evaluate_family_member_eligibility(member, primary_profile, lang: str = "en") -> dict:
    """Evaluate a family member independently without assuming primary citizen eligibility applies to them."""
    pseudo = SimpleNamespace(
        age=member.age,
        gender=member.gender,
        occupation=member.occupation,
        disability_status=member.disability_status,
        disability_percentage=member.disability_percentage,
        annual_family_income=member.annual_income if member.annual_income is not None else getattr(primary_profile, "annual_family_income", None),
        state=getattr(primary_profile, "state", None),
        residence_type=getattr(primary_profile, "residence_type", None),
        ration_card_type=getattr(primary_profile, "ration_card_type", None),
        is_student=member.is_student,
        is_farmer=member.is_farmer,
        is_pregnant_or_lactating=None,
        marital_status=None,
    )
    return evaluate_profile_eligibility(pseudo, lang=lang)
