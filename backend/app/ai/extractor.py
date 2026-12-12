"""Profile field extraction from English, Kannada, and mixed speech/text."""

import re
from app.ai.gemini_client import call_gemini_json, is_gemini_configured

KARNATAKA_DISTRICTS = [
    "bengaluru", "bangalore", "mysuru", "mysore", "mandya", "mangaluru", "mangalore",
    "dharwad", "hubballi", "hubli", "belagavi", "belgaum", "kalaburagi", "gulbarga",
    "tumakuru", "tumkur", "shivamogga", "shimoga", "udupi", "hassan", "ballari", "bellary",
    "vijayapura", "bijapur", "raichur", "bidar", "kolar", "chikkamagaluru", "davangere",
    "chitradurga", "kodagu", "bagalkot", "gadag", "haveri", "koppal", "yadgir",
    "chamarajanagar", "chikkaballapur", "ramanagara", "vijayanagara", "uttara kannada",
    "dakshina kannada",
]

INDIAN_STATES = [
    "karnataka", "maharashtra", "tamil nadu", "kerala", "andhra pradesh", "telangana",
    "goa", "delhi", "uttar pradesh", "rajasthan", "gujarat", "madhya pradesh", "bihar",
    "west bengal", "odisha", "punjab", "haryana", "assam", "jharkhand", "chhattisgarh",
]

OCCUPATION_MAP = {
    "farmer": "Farmer",
    "agriculture": "Farmer",
    "cultivator": "Farmer",
    "ರೈತ": "Farmer",
    "ಕೃಷಿಕ": "Farmer",
    "student": "Student",
    "studying": "Student",
    "college": "Student",
    "ವಿದ್ಯಾರ್ಥಿ": "Student",
    "ವಿದ್ಯಾರ್ಥಿನಿ": "Student",
    "homemaker": "Homemaker",
    "housewife": "Homemaker",
    "ಗೃಹಿಣಿ": "Homemaker",
    "vendor": "Street Vendor",
    "hawker": "Street Vendor",
    "artisan": "Artisan",
    "carpenter": "Artisan",
    "tailor": "Artisan",
    "weaver": "Artisan",
    "mason": "Artisan",
    "blacksmith": "Artisan",
    "potter": "Artisan",
    "shopkeeper": "Self Employed",
    "business": "Entrepreneur",
    "entrepreneur": "Entrepreneur",
    "self employed": "Self Employed",
    "labourer": "Daily Wage Worker",
    "worker": "Daily Wage Worker",
    "coolie": "Daily Wage Worker",
    "ಕೂಲಿ": "Daily Wage Worker",
    "unemployed": "Unemployed",
    "job seeker": "Unemployed",
    "ನಿರುದ್ಯೋಗಿ": "Unemployed",
    "retired": "Retired",
    "ನಿವೃತ್ತ": "Retired",
}


def _regex_extract(text: str, current_expected_field: str | None = None) -> dict:
    """Deterministic extraction of citizen fields from natural English/Kannada text. Never invents fields."""
    extracted = {}
    t = (text or "").strip()
    lower = t.lower()

    # 1. Name extraction
    name_patterns = [
        r"(?:my name is|i am|i'm|name is|this is|call me)\s+([A-Za-z][A-Za-z\s]{1,40}?)(?:\.|,|\band\b|\bi am\b|\bi'm\b|$)",
        r"ನನ್ನ ಹೆಸರು\s+([^\s,\.]+(?:\s+[^\s,\.]+)?)",
    ]
    for pat in name_patterns:
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip(" .,")
            # Avoid capturing occupation/age phrases like "I am 45" or "I am a farmer"
            if candidate and not re.match(r"^(\d+|a\s+\w+|an\s+\w+|farmer|student|male|female|from\s+)", candidate, re.I):
                extracted["full_name"] = candidate.title()
                break

    if "full_name" not in extracted and current_expected_field == "full_name":
        # Direct short name answer (e.g. "Ramesh" or "ರಮೇಶ್")
        if 2 <= len(t) <= 50 and not re.search(r"\d", t) and len(t.split()) <= 4:
            if not any(w in lower for w in ("hi", "hello", "yes", "no", "okay", "skip", "change")):
                extracted["full_name"] = t.strip(" .,")

    # 2. Age extraction
    age_patterns = [
        r"(\d{1,3})\s*(?:years old|year old|yrs old|yrs|years|ವರ್ಷ|ವಯಸ್ಸು)",
        r"(?:age is|age|my age is|ವಯಸ್ಸು)\s*[:\-]?\s*(\d{1,3})",
    ]
    for pat in age_patterns:
        m = re.search(pat, lower)
        if m:
            age_val = int(m.group(1))
            if 1 <= age_val <= 115:
                extracted["age"] = age_val
                break
    if "age" not in extracted and current_expected_field == "age":
        m = re.fullmatch(r"\s*(\d{1,3})\s*", t)
        if m and 1 <= int(m.group(1)) <= 115:
            extracted["age"] = int(m.group(1))

    # 3. PIN code (6 digits starting 1-9)
    pin_match = re.search(r"\b([1-9]\d{5})\b", t)
    if pin_match:
        pin = pin_match.group(1)
        extracted["pin_code"] = pin
        if pin.startswith(("56", "57", "58", "59")):
            extracted.setdefault("state", "Karnataka")

    # 4. State & District
    for st in INDIAN_STATES:
        if re.search(rf"\b{re.escape(st)}\b", lower):
            extracted["state"] = st.title()
            break
    if "ಕರ್ನಾಟಕ" in t:
        extracted["state"] = "Karnataka"

    for dist in KARNATAKA_DISTRICTS:
        if re.search(rf"\b{re.escape(dist)}\b", lower):
            norm = "Bengaluru" if dist in ("bangalore", "bengaluru") else "Mysuru" if dist in ("mysore", "mysuru") else dist.title()
            extracted["district"] = norm
            extracted.setdefault("state", "Karnataka")
            break

    # 5. Gender
    if re.search(r"\b(female|woman|girl|lady)\b", lower) or "ಮಹಿಳೆ" in t or "ಹೆಂಗಸು" in t:
        extracted["gender"] = "Female"
    elif re.search(r"\b(male|man|boy)\b", lower) or "ಪುರುಷ" in t or "ಗಂಡಸು" in t:
        extracted["gender"] = "Male"
    elif re.search(r"\b(transgender|third gender)\b", lower) or "ಲಿಂಗತ್ವ" in t:
        extracted["gender"] = "Transgender"

    # 6. Occupation
    for kw, normalized in OCCUPATION_MAP.items():
        if kw in lower or kw in t:
            extracted["occupation"] = normalized
            if normalized == "Farmer":
                extracted["is_farmer"] = True
            if normalized == "Student":
                extracted["is_student"] = True
            break

    # 7. Disability
    if "prefer not to disclose" in lower or "don't want to say" in lower or "skip" == lower:
        if current_expected_field == "disability_status":
            extracted["disability_status"] = "Prefer not to disclose"
    elif any(w in lower for w in ("no disability", "not disabled", "none", "ಇಲ್ಲ")) and current_expected_field == "disability_status":
        extracted["disability_status"] = "None"
    elif any(w in lower for w in ("disabled", "disability", "handicapped", "divyang", "ಅಂಗವಿಕಲ")):
        if not ("no disability" in lower or "not disabled" in lower):
            extracted["disability_status"] = "Yes"
            pct_m = re.search(r"(\d{1,3})\s*%", t)
            if pct_m and 1 <= int(pct_m.group(1)) <= 100:
                extracted["disability_percentage"] = int(pct_m.group(1))

    # 8. Annual family income
    lakh_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|ಲಕ್ಷ)", lower)
    if lakh_m:
        extracted["annual_family_income"] = int(float(lakh_m.group(1)) * 100000)
    else:
        inc_m = re.search(r"(?:income|earn|salary|ಆದಾಯ)[^\d]{0,20}(\d{4,8})", lower)
        if inc_m:
            extracted["annual_family_income"] = int(inc_m.group(1))
        elif current_expected_field == "annual_family_income":
            num_m = re.search(r"(\d{4,8})", t.replace(",", ""))
            if num_m:
                extracted["annual_family_income"] = int(num_m.group(1))

    # 9. Rural / Urban
    if re.search(r"\b(rural|village|grama|ಗ್ರಾಮೀಣ|ಹಳ್ಳಿ)\b", lower) or "ಗ್ರಾಮೀಣ" in t:
        extracted["residence_type"] = "Rural"
    elif re.search(r"\b(urban|city|town|metro|ನಗರ)\b", lower) or "ನಗರ" in t:
        extracted["residence_type"] = "Urban"

    # 10. Ration card
    if "bpl" in lower or "ಬಿಪಿಎಲ್" in t:
        extracted["ration_card_type"] = "BPL"
    elif "aay" in lower or "antyodaya" in lower:
        extracted["ration_card_type"] = "AAY"
    elif "apl" in lower or "ಎಪಿಎಲ್" in t:
        extracted["ration_card_type"] = "APL"

    # 11. Address if explicitly answering address
    if current_expected_field == "address" and len(t) >= 4 and "address" not in extracted:
        extracted["address"] = t.strip()

    return extracted


def extract_profile_fields(text: str, current_expected_field: str | None = None) -> dict:
    """Extract profile fields from user message using deterministic parser + Gemini refinement (if configured)."""
    result = _regex_extract(text, current_expected_field=current_expected_field)

    if is_gemini_configured():
        sys_prompt = (
            "You extract structured citizen registration fields from English, Kannada, or mixed text. "
            "Return ONLY valid JSON with keys from: full_name, age, occupation, gender, disability_status, "
            "disability_percentage, annual_family_income, pin_code, address, state, district, residence_type, "
            "ration_card_type. ONLY include fields explicitly stated by the user. Never invent or guess missing fields."
        )
        user_prompt = f"Current expected field: {current_expected_field or 'any'}\nUser message: {text}"
        ai_data = call_gemini_json(sys_prompt, user_prompt)
        if ai_data:
            allowed_keys = {
                "full_name", "age", "occupation", "gender", "disability_status",
                "disability_percentage", "annual_family_income", "pin_code",
                "address", "state", "district", "residence_type", "ration_card_type",
            }
            for k, v in ai_data.items():
                if k in allowed_keys and v not in (None, "", "null", "unknown"):
                    result.setdefault(k, v)

    return result
