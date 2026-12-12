"""Natural, Friendly, Context-Aware Kannada + English Conversational AI & Voice Registration Engine."""

import re
from app.ai.extractor import extract_profile_fields
from app.ai.gemini_client import call_gemini, is_gemini_configured
from app.ai.language import detect_language
from app.eligibility.engine import evaluate_profile_eligibility
from app.models import CitizenProfile, Scheme

REGISTRATION_QUESTIONS = [
    {
        "field": "full_name",
        "en": "May I know your full name?",
        "kn": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಪೂರ್ಣ ಹೆಸರನ್ನು ತಿಳಿಸುವಿರಾ?",
    },
    {
        "field": "age",
        "en": "Thank you! How old are you?",
        "kn": "ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?",
    },
    {
        "field": "occupation",
        "en": "What is your occupation? For example, farmer, student, artisan, homemaker, or business?",
        "kn": "ನಿಮ್ಮ ವೃತ್ತಿ ಏನು? ಉದಾಹರಣೆಗೆ ರೈತ, ವಿದ್ಯಾರ್ಥಿ, ಕುಶಲಕರ್ಮಿ, ಗೃಹಿಣಿ ಅಥವಾ ವ್ಯಾಪಾರಿ?",
    },
    {
        "field": "gender",
        "en": "May I know your gender (Male, Female, or Other)?",
        "kn": "ನಿಮ್ಮ ಲಿಂಗವನ್ನು ತಿಳಿಸುವಿರಾ (ಪುರುಷ, ಮಹಿಳೆ, ಅಥವಾ ಇತರೆ)?",
    },
    {
        "field": "state",
        "en": "Which state and district do you live in? For example, Karnataka, Mandya.",
        "kn": "ನೀವು ಯಾವ ರಾಜ್ಯ ಮತ್ತು ಜಿಲ್ಲೆಯಲ್ಲಿ ವಾಸಿಸುತ್ತಿದ್ದೀರಿ? ಉದಾಹರಣೆಗೆ ಕರ್ನಾಟಕ, ಮಂಡ್ಯ.",
    },
    {
        "field": "residence_type",
        "en": "Do you live in a rural (village) or urban (city/town) area?",
        "kn": "ನೀವು ಗ್ರಾಮೀಣ (ಹಳ್ಳಿ) ಅಥವಾ ನಗರ ಪ್ರದೇಶದಲ್ಲಿ ವಾಸಿಸುತ್ತಿದ್ದೀರಾ?",
    },
    {
        "field": "pin_code",
        "en": "What is your 6-digit PIN code and residential address?",
        "kn": "ನಿಮ್ಮ 6 ಅಂಕಿಯ ಪಿನ್ ಕೋಡ್ ಮತ್ತು ವಿಳಾಸವನ್ನು ತಿಳಿಸುವಿರಾ?",
    },
    {
        "field": "annual_family_income",
        "en": "What is your approximate annual family income in rupees? (You can also mention if you hold a BPL/APL ration card.)",
        "kn": "ನಿಮ್ಮ ಕುಟುಂಬದ ವಾರ್ಷಿಕ ಆದಾಯ ಅಂದಾಜು ಎಷ್ಟು? (ಬಿಪಿಎಲ್/ಎಪಿಎಲ್ ಕಾರ್ಡ್ ಇದ್ದರೆ ಅದನ್ನೂ ತಿಳಿಸಿ.)",
    },
    {
        "field": "disability_status",
        "en": "Do you have any disability? You can say Yes, No, or Prefer not to disclose.",
        "kn": "ನಿಮಗೆ ಯಾವುದೇ ಅಂಗವೈಕಲ್ಯವಿದೆಯೇ? ಹೌದು, ಇಲ್ಲ ಅಥವಾ ತಿಳಿಸಲು ಇಚ್ಛಿಸುವುದಿಲ್ಲ ಎಂದು ಹೇಳಬಹುದು.",
    },
]


def get_first_greeting_and_question(lang: str = "en") -> str:
    """Exact first greeting + name question for Section 6 audio/display fix."""
    if lang == "kn":
        return (
            "ನಮಸ್ಕಾರ! ಸ್ಕೀಮ್‌ಸಾಥಿ (SchemeSaathi) ಗೆ ಸ್ವಾಗತ. ನಿಮಗೆ ಸೂಕ್ತವಾದ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳನ್ನು "
            "ಹುಡುಕಲು ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ಮೊದಲು, ನಿಮ್ಮ ಹೆಸರೇನು?"
        )
    return (
        "Hello! Welcome to SchemeSaathi. I'll help you find government schemes that may be suitable for you. "
        "First, may I know your name?"
    )


def build_profile_readback(profile: CitizenProfile, lang: str = "en") -> str:
    """Build mandatory Section 7 read-back text in English or Kannada."""
    if lang == "kn":
        lines = [
            "ನಿಮ್ಮ ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ:",
            f"ನಿಮ್ಮ ಹೆಸರು: {profile.full_name or 'ನೀಡಿಲ್ಲ'}.",
            f"ನಿಮ್ಮ ವಯಸ್ಸು: {profile.age if profile.age is not None else 'ನೀಡಿಲ್ಲ'}.",
            f"ನಿಮ್ಮ ವೃತ್ತಿ: {profile.occupation or 'ನೀಡಿಲ್ಲ'}.",
            f"ಲಿಂಗ: {profile.gender or 'ನೀಡಿಲ್ಲ'}.",
            f"ಪಿನ್ ಕೋಡ್: {profile.pin_code or 'ನೀಡಿಲ್ಲ'}.",
            f"ವಿಳಾಸ: {profile.address or profile.district or 'ನೀಡಿಲ್ಲ'}, {profile.state or ''}.",
            f"ಪ್ರದೇಶ: {profile.residence_type or 'ನೀಡಿಲ್ಲ'}.",
            f"ವಾರ್ಷಿಕ ಕುಟುಂಬ ಆದಾಯ: {f'₹{profile.annual_family_income:,}' if profile.annual_family_income is not None else 'ನೀಡಿಲ್ಲ'}.",
            f"ಅಂಗವೈಕಲ್ಯ ಸ್ಥಿತಿ: {profile.disability_status or 'ನೀಡಿಲ್ಲ'}.",
            "ಈ ಎಲ್ಲಾ ಮಾಹಿತಿ ಸರಿಯಾಗಿದೆಯೇ? ಸರಿ ಇದ್ದರೆ 'ಸರಿ ಇದೆ' ಅಥವಾ 'Confirm' ಎಂದು ಹೇಳಿ, ಅಥವಾ ಬದಲಾವಣೆ ಬೇಕಾದರೆ ತಿಳಿಸಿ.",
        ]
        return " ".join(lines)

    lines = [
        "Please check your collected details:",
        f"Your name is {profile.full_name or 'not provided'}.",
        f"Your age is {profile.age if profile.age is not None else 'not provided'}.",
        f"Your occupation is {profile.occupation or 'not provided'}.",
        f"Your gender is {profile.gender or 'not provided'}.",
        f"Your PIN code is {profile.pin_code or 'not provided'}.",
        f"Your address is {profile.address or profile.district or 'not provided'}, {profile.state or ''}.",
        f"Your residence area is {profile.residence_type or 'not provided'}.",
        f"Your annual family income is {f'₹{profile.annual_family_income:,}' if profile.annual_family_income is not None else 'not provided'}.",
        f"Your disability status is {profile.disability_status or 'not provided'}.",
        "Is all this information correct? Say 'Confirm' if everything looks right, or tell me what you would like to change.",
    ]
    return " ".join(lines)


def _next_missing_question(profile: CitizenProfile, lang: str) -> dict | None:
    for q in REGISTRATION_QUESTIONS:
        val = getattr(profile, q["field"], None)
        if val in (None, ""):
            return q
    return None


def _match_scheme_from_text(text: str, active_scheme_code: str | None = None) -> Scheme | None:
    lower = (text or "").lower()
    schemes = Scheme.query.filter_by(verification_status="Verified").all()

    alias_map = {
        "pm kisan": "CENT-01", "pm-kisan": "CENT-01", "kisan samman": "CENT-01",
        "pmfby": "CENT-02", "fasal bima": "CENT-02", "crop insurance": "CENT-02",
        "kcc": "CENT-03", "kisan credit": "CENT-03",
        "pmay-g": "CENT-04", "pmay gramin": "CENT-04", "awaas yojana gramin": "CENT-04",
        "pmay-u": "CENT-05", "pmay urban": "CENT-05", "pmay 2.0": "CENT-05",
        "mgnrega": "CENT-06", "nrega": "CENT-06", "100 days": "CENT-06",
        "day-nrlm": "CENT-07", "nrlm": "CENT-07", "shg": "CENT-07",
        "ignoaps": "CENT-08", "old age pension": "CENT-08",
        "ignwps": "CENT-09", "widow pension": "CENT-09",
        "igndps": "CENT-10", "disability pension": "CENT-10",
        "ayushman": "CENT-11", "pm-jay": "CENT-11", "pmjay": "CENT-11",
        "pmmvy": "CENT-12", "matru vandana": "CENT-12",
        "anganwadi": "CENT-13", "poshan": "CENT-13",
        "ujjwala": "CENT-14", "pmuy": "CENT-14",
        "jan dhan": "CENT-15", "pmjdy": "CENT-15",
        "svanidhi": "CENT-16", "street vendor": "CENT-16",
        "vishwakarma": "CENT-17",
        "mudra": "CENT-18", "pmmy": "CENT-18",
        "nmms": "CENT-19", "means-cum-merit": "CENT-19",
        "pm-usp": "CENT-20", "central sector scholarship": "CENT-20",
        "gruha lakshmi": "KAR-01", "ಗೃಹ ಲಕ್ಷ್ಮಿ": "KAR-01",
        "gruha jyothi": "KAR-02", "ಗೃಹ ಜ್ಯೋತಿ": "KAR-02",
        "shakti": "KAR-03", "ಶಕ್ತಿ": "KAR-03",
        "anna bhagya": "KAR-04", "ಅನ್ನ ಭಾಗ್ಯ": "KAR-04",
        "yuva nidhi": "KAR-05", "ಯುವ ನಿಧಿ": "KAR-05",
        "raitha vidya": "KAR-06", "ರೈತ ವಿದ್ಯಾ": "KAR-06",
        "sandhya suraksha": "KAR-07", "ಸಂಧ್ಯಾ ಸುರಕ್ಷಾ": "KAR-07",
        "manaswini": "KAR-08", "ಮನಸ್ವಿನಿ": "KAR-08",
        "mythri": "KAR-09", "maithri": "KAR-09", "ಮೈತ್ರಿ": "KAR-09",
        "basava vasati": "KAR-10", "ಬಸವ ವಸತಿ": "KAR-10",
    }
    for alias, code in alias_map.items():
        if alias in lower or alias in (text or ""):
            match = next((s for s in schemes if s.scheme_code == code), None)
            if match:
                return match

    for s in schemes:
        if s.name_en.lower() in lower or s.scheme_code.lower() in lower:
            return s

    if active_scheme_code and any(
        pron in lower for pron in ("its ", "this scheme", "that scheme", "what about", "documents required", "required documents", "where can i apply", "how to apply", "am i eligible", "similar scheme", "ಇದರ", "ದಾಖಲೆ")
    ):
        return next((s for s in schemes if s.scheme_code == active_scheme_code), None)

    return None


def _handle_casual_greeting(text: str, lang: str) -> tuple[str, str] | None:
    lower = re.sub(r"[!.,?]+", "", (text or "").strip().lower())
    greetings = {
        "hi", "hii", "hiii", "hello", "hey", "helo", "namaste", "namaskara",
        "good morning", "good afternoon", "good evening", "ನಮಸ್ಕಾರ", "ಹಾಯ್", "ಹಲೋ",
    }
    if lower in greetings:
        if lang == "kn":
            return (
                "ನಮಸ್ಕಾರ! ಸ್ಕೀಮ್‌ಸಾಥಿಗೆ ಸ್ವಾಗತ. ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ? ನೀವು ಸರ್ಕಾರಿ ಯೋಜನೆಗಳ ಬಗ್ಗೆ ಕೇಳಬಹುದು ಅಥವಾ ಧ್ವನಿ ನೋಂದಣಿಯನ್ನು ಪ್ರಾರಂಭಿಸಬಹುದು.",
                "greeting",
            )
        return (
            "Hello! Welcome to SchemeSaathi. How can I help you today? You can ask me about any government scheme, documents, or start finding schemes for yourself.",
            "greeting",
        )

    if lower in {"how are you", "how are you doing", "ಹೇಗಿದ್ದೀರಾ", "ಚೆನ್ನಾಗಿದ್ದೀರಾ"}:
        if lang == "kn":
            return ("ನಾನು ಚೆನ್ನಾಗಿದ್ದೇನೆ, ಕೇಳಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು! ಇಂದು ನಿಮಗೆ ಯಾವ ಸರ್ಕಾರಿ ಯೋಜನೆಯ ಬಗ್ಗೆ ಸಹಾಯ ಬೇಕು?", "casual")
        return ("I'm doing well, thank you for asking! How can I help you today?", "casual")

    if lower in {"thank you", "thanks", "thankyou", "dhanyavada", "ಧನ್ಯವಾದ", "ಧನ್ಯವಾದಗಳು"}:
        if lang == "kn":
            return ("ಸ್ವಾಗತ! ನಿಮಗೆ ಸಹಾಯ ಮಾಡಲು ನನಗೆ ಸಂತೋಷವಾಗಿದೆ. ಬೇರೆ ಯಾವುದೇ ಪ್ರಶ್ನೆ ಇದ್ದರೆ ಕೇಳಿ.", "thanks")
        return ("You're welcome! I'm happy to help. Let me know if you have any other questions.", "thanks")

    if lower in {"bye", "goodbye", "see you", "ಬೈ", "ಹೋಗಿ ಬರುತ್ತೇನೆ"}:
        if lang == "kn":
            return ("ಧನ್ಯವಾದಗಳು! ಮತ್ತೆ ಸಹಾಯ ಬೇಕಾದಾಗ ಯಾವಾಗ ಬೇಕಾದರೂ ಬನ್ನಿ.", "goodbye")
        return ("Goodbye! Take care. You can come back whenever you need help with government schemes.", "goodbye")

    if lower in {"who are you", "what can you do", "ನೀವು ಯಾರು", "ನೀವು ಏನು ಮಾಡುತ್ತೀರಿ"}:
        if lang == "kn":
            return (
                "ನಾನು ಸ್ಕೀಮ್‌ಸಾಥಿ (SchemeSaathi), ನಿಮ್ಮ ಸ್ನೇಹಪರ ಸಹಾಯಕ. ಕೇಂದ್ರ ಮತ್ತು ಕರ್ನಾಟಕ ಸರ್ಕಾರದ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಲು, ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಲು, ಅಗತ್ಯ ದಾಖಲೆಗಳನ್ನು ಸಿದ್ಧಪಡಿಸಲು ಮತ್ತು ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ ತಿಳಿಸಲು ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
                "about_assistant",
            )
        return (
            "I'm SchemeSaathi, your friendly assistant. I can help you discover verified Central and Karnataka government schemes, check your eligibility, prepare required documents, and learn how to apply.",
            "about_assistant",
        )

    if lower in {"ok", "okay", "yes", "no", "ಸರಿ", "ಹೌದು", "ಇಲ್ಲ"}:
        if lang == "kn":
            return ("ಸರಿ! ನಿಮಗೆ ಯಾವುದೇ ಸರ್ಕಾರಿ ಯೋಜನೆಯ ಮಾಹಿತಿ ಅಥವಾ ಅರ್ಹತೆ ಪರಿಶೀಲನೆ ಬೇಕಿದ್ದರೆ ಕೇಳಿ.", "acknowledgement")
        return ("Got it! Feel free to ask about any scheme, required documents, or tap Start Voice Discovery whenever you're ready.", "acknowledgement")

    return None


def _handle_app_howto(text: str, lang: str) -> tuple[str, str] | None:
    lower = (text or "").lower()
    if "upload" in lower and "document" in lower:
        msg = (
            "ದಾಖಲೆ ಅಪ್‌ಲೋಡ್ ಮಾಡಲು 'Documents' ವಿಭಾಗಕ್ಕೆ ಹೋಗಿ. ನೀವು ಕ್ಯಾಮೆರಾದಿಂದ ಫೋಟೋ ತೆಗೆಯಬಹುದು, ಗ್ಯಾಲರಿಯಿಂದ ಆಯ್ಕೆ ಮಾಡಬಹುದು ಅಥವಾ PDF/JPG/PNG ಫೈಲ್ ಅಪ್‌ಲೋಡ್ ಮಾಡಬಹುದು."
            if lang == "kn"
            else "To upload a document, go to the Documents section or open a scheme's checklist. You can capture using Camera, pick from Gallery, or upload a PDF, JPG, JPEG, or PNG file."
        )
        return msg, "howto_upload"

    if ("change" in lower or "edit" in lower) and ("name" in lower or "profile" in lower or "age" in lower or "occupation" in lower):
        msg = (
            "ನಿಮ್ಮ ಹೆಸರು ಅಥವಾ ವಿವರಗಳನ್ನು ಬದಲಾಯಿಸಲು Profile / Confirmation ಪುಟದಲ್ಲಿ 'Edit My Details' ಒತ್ತಿ, ಅಥವಾ ಇಲ್ಲಿ 'ನನ್ನ ವಯಸ್ಸು 46' ಎಂದು ಹೇಳಿ."
            if lang == "kn"
            else "You can edit your name or profile details anytime by clicking 'Edit My Details' on your Profile page, or simply tell me here (for example, 'My age is 46')."
        )
        return msg, "howto_edit"

    if "language" in lower and ("change" in lower or "switch" in lower or "kannada" in lower or "english" in lower):
        msg = (
            "ಮೇಲ್ಭಾಗದಲ್ಲಿರುವ ಭಾಷಾ ಆಯ್ಕೆ (English / ಕನ್ನಡ) ಬಟನ್ ಒತ್ತಿ ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಭಾಷೆಯನ್ನು ಬದಲಾಯಿಸಬಹುದು."
            if lang == "kn"
            else "You can switch between English and Kannada anytime using the language toggle at the top of the screen."
        )
        return msg, "howto_language"

    if "without login" in lower or "login" in lower and ("need" in lower or "required" in lower or "without" in lower):
        msg = (
            "ಹೌದು! ಲಾಗಿನ್ ಇಲ್ಲದೆಯೇ ನೀವು ಸ್ಕೀಮ್‌ಸಾಥಿಯ ಎಲ್ಲಾ ಮುಖ್ಯ ಸೇವೆಗಳನ್ನು ಬಳಸಬಹುದು. ನಿಮ್ಮ ಮಾಹಿತಿಯನ್ನು ಸೇವ್ ಮಾಡಲು ಮಾತ್ರ ಮೊಬೈಲ್ OTP ಲಾಗಿನ್ ಐಚ್ಛಿಕವಾಗಿರುತ್ತದೆ."
            if lang == "kn"
            else "Yes! You can use all core SchemeSaathi features—AI assistance, scheme discovery, eligibility checks, and document checklists—without logging in. Mobile OTP login is completely optional for saving your profile."
        )
        return msg, "howto_login"

    if "eligible schemes" in lower or "see my schemes" in lower:
        msg = (
            "ನಿಮ್ಮ ಅರ್ಹ ಯೋಜನೆಗಳನ್ನು ನೋಡಲು 'Get Started' ಒತ್ತಿ ನಿಮ್ಮ ವಿವರಗಳನ್ನು ದೃಢೀಕರಿಸಿ — ತಕ್ಷಣವೇ ಅರ್ಹ ಯೋಜನೆಗಳ ಪುಟಕ್ಕೆ ಕರೆದೊಯ್ಯಲಾಗುತ್ತದೆ."
            if lang == "kn"
            else "To view your eligible schemes, tap 'Get Started' to answer a few simple questions and confirm your profile—you will be automatically taken to your Eligible Schemes Results page."
        )
        return msg, "howto_results"

    return None


def _answer_scheme_question(text: str, scheme: Scheme, profile: CitizenProfile | None, lang: str) -> str:
    lower = (text or "").lower()
    use_kn = lang == "kn"
    name = scheme.name_kn if use_kn else scheme.name_en

    if any(w in lower for w in ("document", "documents", "certificate", "daakhale", "ದಾಖಲೆ", "ಪ್ರಮಾಣಪತ್ರ")):
        docs = scheme.documents
        if not docs:
            return (
                f"{name} ಯೋಜನೆಗೆ ದೃಢೀಕೃತ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಸದ್ಯ ಲಭ್ಯವಿಲ್ಲ."
                if use_kn
                else f"No verified document checklist is currently listed for {name}."
            )
        if "why" in lower or "ಯಾಕೆ" in lower or "ಏಕೆ" in lower:
            lines = [f"• {d.document_name_kn if use_kn else d.document_name_en}: {d.why_required_kn if use_kn else d.why_required_en}" for d in docs]
        elif "where" in lower or "get" in lower or "ಎಲ್ಲಿ" in lower:
            lines = [f"• {d.document_name_kn if use_kn else d.document_name_en}: {d.where_to_get_kn or d.issuing_authority if use_kn else d.where_to_get_en or d.issuing_authority}" for d in docs]
        else:
            lines = [
                f"• {d.document_name_kn if use_kn else d.document_name_en} ({'ಕಡ್ಡಾಯ' if (use_kn and d.is_mandatory) else 'ಐಚ್ಛಿಕ' if use_kn else 'Mandatory' if d.is_mandatory else 'Optional'}) — {d.why_required_kn if use_kn else d.why_required_en}"
                for d in docs
            ]
        header = f"{name} ಯೋಜನೆಗೆ ಬೇಕಾದ ದಾಖಲೆಗಳು:\n" if use_kn else f"Verified documents required for {name}:\n"
        return header + "\n".join(lines)

    if any(w in lower for w in ("eligible", "eligibility", "qualify", "ಅರ್ಹ", "ಅರ್ಹತೆ")):
        if profile and profile.profile_confirmed:
            eval_res = evaluate_profile_eligibility(profile, lang=lang, target_scheme_id=scheme.id)
            if eval_res["all_evaluated"]:
                r = eval_res["all_evaluated"][0]
                status = r["status"]
                expl = r["explanation"]
                return (
                    f"{name} ಅರ್ಹತೆ ಫಲಿತಾಂಶ: {status}. {expl}"
                    if use_kn
                    else f"Eligibility check for {name}: {status}. {expl}"
                )
        cond = scheme.eligibility_rule.conditions_text_kn if (use_kn and scheme.eligibility_rule) else (scheme.eligibility_rule.conditions_text_en if scheme.eligibility_rule else "")
        return (
            f"{name} ಅರ್ಹತಾ ನಿಯಮಗಳು: {cond}"
            if use_kn
            else f"Eligibility criteria for {name}: {cond} (Confirm your profile so I can check your personal eligibility automatically.)"
        )

    if any(w in lower for w in ("apply", "where", "link", "website", "procedure", "ಅರ್ಜಿ", "ಎಲ್ಲಿ")):
        proc = scheme.application_procedure_kn if use_kn else scheme.application_procedure_en
        url = scheme.official_application_url or scheme.official_info_url or ""
        return (
            f"{name} ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ:\n{proc}\nಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್: {url}"
            if use_kn
            else f"How to apply for {name}:\n{proc}\nOfficial website: {url}"
        )

    if any(w in lower for w in ("similar", "alternative", "other scheme", "ಬೇರೆ ಯೋಜನೆ")):
        peers = Scheme.query.filter(
            Scheme.category == scheme.category,
            Scheme.id != scheme.id,
            Scheme.verification_status == "Verified",
            Scheme.current_status == "Active",
        ).limit(3).all()
        if not peers:
            return (
                f"{name} ವರ್ಗದಲ್ಲಿ ಸದ್ಯಕ್ಕೆ ಬೇರೆ ದೃಢೀಕೃತ ಪರ್ಯಾಯ ಯೋಜನೆಗಳು ಕಂಡುಬಂದಿಲ್ಲ."
                if use_kn
                else f"No other verified schemes in the exact '{scheme.category}' category were found right now."
            )
        names = ", ".join(p.name_kn if use_kn else p.name_en for p in peers)
        return (
            f"{name} ಗೆ ಸಂಬಂಧಿಸಿದ ಇತರ ದೃಢೀಕೃತ ಯೋಜನೆಗಳು: {names}."
            if use_kn
            else f"Similar verified schemes in '{scheme.category}': {names}."
        )

    # Default scheme overview grounded strictly in verified DB record
    desc = scheme.detailed_description_kn if use_kn else scheme.detailed_description_en
    benefits = scheme.benefits_kn if use_kn else scheme.benefits_en
    url = scheme.official_info_url or scheme.official_application_url or ""
    if use_kn:
        return f"{name}:\n{desc}\n\nಪ್ರಮುಖ ಲಾಭಗಳು: {benefits}\nಅಧಿಕೃತ ಮಾಹಿತಿ: {url}"
    return f"{name}:\n{desc}\n\nBenefits: {benefits}\nOfficial link: {url}"


def process_chat_turn(
    session,
    profile: CitizenProfile,
    user_text: str,
    requested_lang: str | None = None,
    mode: str | None = None,
) -> dict:
    """Handle either voice registration or natural conversational AI assistant turn."""
    detected_lang, lang_conf, _ = detect_language(user_text, fallback=requested_lang or session.language or "en")
    # If user explicitly picked a manual language, respect it unless user actually spoke Kannada script
    lang = requested_lang if requested_lang in ("en", "kn") else detected_lang
    if detected_lang == "kn" and lang_conf >= 0.9:
        lang = "kn"

    session.language = lang
    profile.selected_language = lang
    ctx = session.get_context()
    active_mode = mode or session.mode or "assistant"
    lower = (user_text or "").strip().lower()

    # Check if user asks to repeat
    if any(p in lower for p in ("repeat", "say again", "ಮತ್ತೊಮ್ಮೆ", "ಪುನಃ ಹೇಳಿ")):
        if active_mode == "registration":
            if ctx.get("awaiting_confirmation"):
                reply = build_profile_readback(profile, lang)
            else:
                q = _next_missing_question(profile, lang)
                reply = (q["kn"] if lang == "kn" else q["en"]) if q else build_profile_readback(profile, lang)
            return {"reply": reply, "language": lang, "intent": "repeat", "profile": profile.to_dict(), "context": ctx}

    # Check if user is in registration mode or correcting profile fields
    if active_mode == "registration":
        # Confirmation acceptance
        if ctx.get("awaiting_confirmation") and any(
            w in lower for w in ("confirm", "yes", "correct", "right", "ok", "okay", "ಸರಿ", "ಹೌದು")
        ):
            profile.profile_confirmed = True
            ctx["awaiting_confirmation"] = False
            session.mode = "assistant"
            session.set_context(ctx)
            reply = (
                "ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ಮಾಹಿತಿಯನ್ನು ದೃಢೀಕರಿಸಲಾಗಿದೆ. ಈಗ ನಿಮಗೆ ಸೂಕ್ತವಾದ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕುತ್ತಿದ್ದೇವೆ..."
                if lang == "kn"
                else "Thank you! Your details are confirmed. Finding government schemes suitable for you..."
            )
            return {
                "reply": reply,
                "language": lang,
                "intent": "profile_confirmed",
                "redirect_to": "/results",
                "profile": profile.to_dict(),
                "context": ctx,
            }

        expected_field = ctx.get("expected_field")
        extracted = extract_profile_fields(user_text, current_expected_field=expected_field)

        # Apply extracted fields cleanly
        for k, v in extracted.items():
            if hasattr(profile, k):
                setattr(profile, k, v)

        # If awaiting confirmation and user made a correction, re-read the updated profile!
        if ctx.get("awaiting_confirmation") and extracted:
            reply = build_profile_readback(profile, lang)
            return {
                "reply": reply,
                "language": lang,
                "intent": "profile_corrected_readback",
                "extracted_data": extracted,
                "awaiting_confirmation": True,
                "profile": profile.to_dict(),
                "context": ctx,
            }

        next_q = _next_missing_question(profile, lang)
        if not next_q:
            ctx["awaiting_confirmation"] = True
            ctx["expected_field"] = None
            session.set_context(ctx)
            reply = build_profile_readback(profile, lang)
            return {
                "reply": reply,
                "language": lang,
                "intent": "profile_readback",
                "extracted_data": extracted,
                "awaiting_confirmation": True,
                "profile": profile.to_dict(),
                "context": ctx,
            }

        ctx["expected_field"] = next_q["field"]
        session.set_context(ctx)
        if not extracted and expected_field and len(user_text.strip()) > 0:
            # Gentle clarification without scolding
            clarify = (
                "ಕ್ಷಮಿಸಿ, ಅದನ್ನು ನಾನು ಸ್ಪಷ್ಟವಾಗಿ ಗುರುತಿಸಲಾಗಲಿಲ್ಲ. "
                if lang == "kn"
                else "I didn't quite catch that detail clearly. "
            )
            reply = clarify + (next_q["kn"] if lang == "kn" else next_q["en"])
        else:
            reply = next_q["kn"] if lang == "kn" else next_q["en"]

        return {
            "reply": reply,
            "language": lang,
            "intent": "registration_question",
            "expected_field": next_q["field"],
            "extracted_data": extracted,
            "profile": profile.to_dict(),
            "context": ctx,
        }

    # --- ASSISTANT MODE (Section 22) ---
    # 1. Casual greetings & small talk
    casual = _handle_casual_greeting(user_text, lang)
    if casual:
        return {"reply": casual[0], "language": lang, "intent": casual[1], "profile": profile.to_dict(), "context": ctx}

    # 2. App how-to questions
    howto = _handle_app_howto(user_text, lang)
    if howto:
        return {"reply": howto[0], "language": lang, "intent": howto[1], "profile": profile.to_dict(), "context": ctx}

    # 3. Profile correction mid-chat (e.g. "My age is 46" or "I am a farmer")
    extracted = extract_profile_fields(user_text, current_expected_field=None)
    if extracted and not _match_scheme_from_text(user_text, None):
        for k, v in extracted.items():
            if hasattr(profile, k):
                setattr(profile, k, v)
        if "occupation" in extracted and "farmer" in str(extracted["occupation"]).lower() and not profile.state:
            reply = (
                "ತುಂಬಾ ಒಳ್ಳೆಯದು! ರೈತರಿಗೆ ಸಂಬಂಧಿಸಿದ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ನಾನು ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ನೀವು ಯಾವ ರಾಜ್ಯದಲ್ಲಿ ವಾಸಿಸುತ್ತಿದ್ದೀರಿ?"
                if lang == "kn"
                else "That's helpful! Are you looking for farmer-related government benefits? May I ask which state you live in?"
            )
            return {"reply": reply, "language": lang, "intent": "natural_followup", "extracted_data": extracted, "profile": profile.to_dict(), "context": ctx}

    # 4. Context-aware scheme / document / eligibility Q&A grounded in DB
    matched_scheme = _match_scheme_from_text(user_text, ctx.get("active_scheme_code"))
    if matched_scheme:
        ctx["active_scheme_code"] = matched_scheme.scheme_code
        session.set_context(ctx)
        grounded_answer = _answer_scheme_question(user_text, matched_scheme, profile, lang)

        # If Gemini is configured, optionally refine phrasing while keeping facts grounded
        if is_gemini_configured():
            sys_inst = (
                "You are SchemeSaathi, a friendly, patient Indian government scheme assistant. "
                f"Respond strictly in {'Kannada' if lang == 'kn' else 'English'}. "
                "Use ONLY the verified facts provided below. Never invent benefits, eligibility rules, deadlines, or links."
            )
            refined = call_gemini(
                sys_inst,
                f"User question: {user_text}\nVerified facts:\n{grounded_answer}",
                temperature=0.2,
            )
            if refined:
                grounded_answer = refined

        return {
            "reply": grounded_answer,
            "language": lang,
            "intent": "scheme_qa",
            "active_scheme_code": matched_scheme.scheme_code,
            "profile": profile.to_dict(),
            "context": ctx,
        }

    # 5. General scheme discovery / Gemini open-ended helpful response
    if is_gemini_configured():
        verified_names = ", ".join(s.name_en for s in Scheme.query.filter_by(verification_status="Verified").all())
        sys_inst = (
            "You are SchemeSaathi, a friendly conversational assistant helping Indian citizens (especially in Karnataka) "
            "discover verified welfare schemes. Keep answers short, warm, and simple. "
            f"Respond strictly in {'Kannada' if lang == 'kn' else 'English'}. "
            "Do NOT invent any scheme benefits, deadlines, or URLs. Verified schemes in our database: " + verified_names
        )
        ai_reply = call_gemini(sys_inst, user_text, temperature=0.4)
        if ai_reply:
            return {"reply": ai_reply, "language": lang, "intent": "general_ai", "profile": profile.to_dict(), "context": ctx}

    # 6. Helpful fallback when no scheme keyword matched
    if lang == "kn":
        reply = (
            "ನಾನು ಕೇಂದ್ರ ಮತ್ತು ಕರ್ನಾಟಕ ಸರ್ಕಾರದ 30 ದೃಢೀಕೃತ ಯೋಜನೆಗಳ ಬಗ್ಗೆ ನಿಮಗೆ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ (ಉದಾ: PM-KISAN, ಗೃಹ ಲಕ್ಷ್ಮಿ, ಗೃಹ ಜ್ಯೋತಿ, ಆಯುಷ್ಮಾನ್ ಭಾರತ್, ವಿದ್ಯಾರ್ಥಿವೇತನ). "
            "ನಿಮ್ಮ ಪ್ರೊಫೈಲ್ ಆಧಾರಿತ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಲು 'Get Started' ಒತ್ತಿ ಅಥವಾ ಯಾವುದೇ ಯೋಜನೆಯ ಹೆಸರು ಕೇಳಿ."
        )
    else:
        reply = (
            "I can help you with 30 verified Central and Karnataka government schemes—such as PM-KISAN, Gruha Lakshmi, Gruha Jyothi, Ayushman Bharat, MUDRA, and scholarships. "
            "Ask me about any scheme, its required documents, or tap 'Start Voice Discovery' to check your eligibility automatically."
        )
    return {"reply": reply, "language": lang, "intent": "helpful_fallback", "profile": profile.to_dict(), "context": ctx}
