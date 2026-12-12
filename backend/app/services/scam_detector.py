"""Government Scheme Scam Alert Analyzer (Section 24).

Analyzes suspicious messages and URLs statically without opening or executing links.
"""

import re
from urllib.parse import urlparse

OFFICIAL_GOV_SUFFIXES = (".gov.in", ".nic.in", ".karnataka.gov.in")
SUSPICIOUS_TLDS = (".xyz", ".top", ".tk", ".ml", ".ga", ".cf", ".gq", ".click", ".buzz", ".work", ".loan", ".info")
URL_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "goo.gl", "cutt.ly", "rb.gy", "is.gd")

PAYMENT_PATTERNS = [
    r"pay\s+(?:rs\.?|₹|inr)?\s*\d+",
    r"registration\s+fee",
    r"processing\s+fee",
    r"security\s+deposit",
    r"upi\s*(?:id|pin|pay)",
    r"send\s+money",
    r"bank\s+charges",
    r"ಹಣ\s+ಪಾವತಿಸಿ",
    r"ಶುಲ್ಕ",
]

OTP_PATTERNS = [
    r"share\s+(?:your\s+)?otp",
    r"send\s+(?:your\s+)?otp",
    r"enter\s+aadhaar\s+otp",
    r"share\s+pin",
    r"cvv",
    r"atm\s+pin",
    r"ಓಟಿಪಿ\s+ಕಳುಹಿಸಿ",
]

URGENCY_AND_PROMISE_PATTERNS = [
    r"100%\s+guaranteed",
    r"instant\s+approval",
    r"claim\s+within\s+\d+\s+hours",
    r"account\s+will\s+be\s+blocked",
    r"last\s+chance\s+today",
    r"congratulations.*won",
    r"free\s+laptop.*click",
    r"pm\s+kisan.*apk",
    r"\.apk\b",
]


def analyze_suspicious_message(content: str, lang: str = "en") -> dict:
    text = (content or "").strip()
    lower = text.lower()
    warnings = []
    risk_score = 0

    for pat in PAYMENT_PATTERNS:
        if re.search(pat, lower):
            warnings.append(
                {
                    "type": "payment_request",
                    "severity": "high",
                    "message": "Asks for fees, deposits, or UPI payment. Official government welfare scheme registration is generally free or uses official gov.in portals."
                    if lang != "kn"
                    else "ಹಣ, ಶುಲ್ಕ ಅಥವಾ UPI ಪಾವತಿ ಕೇಳಲಾಗುತ್ತಿದೆ. ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಯೋಜನೆ ನೋಂದಣಿ ಸಾಮಾನ್ಯವಾಗಿ ಉಚಿತವಾಗಿರುತ್ತದೆ.",
                }
            )
            risk_score += 35
            break

    for pat in OTP_PATTERNS:
        if re.search(pat, lower):
            warnings.append(
                {
                    "type": "otp_or_pin_request",
                    "severity": "high",
                    "message": "Requests OTP, PIN, or CVV. Government officials never ask you to share OTPs or bank PINs over phone/WhatsApp."
                    if lang != "kn"
                    else "OTP ಅಥವಾ PIN ಕೇಳಲಾಗುತ್ತಿದೆ. ಸರ್ಕಾರಿ ಅಧಿಕಾರಿಗಳು ಎಂದಿಗೂ ಫೋನ್ ಅಥವಾ ವಾಟ್ಸಾಪ್‌ನಲ್ಲಿ OTP ಕೇಳುವುದಿಲ್ಲ.",
                }
            )
            risk_score += 40
            break

    for pat in URGENCY_AND_PROMISE_PATTERNS:
        if re.search(pat, lower):
            warnings.append(
                {
                    "type": "false_promise_or_apk",
                    "severity": "high",
                    "message": "Uses urgent pressure, guaranteed-approval claims, or suspicious .apk app download links."
                    if lang != "kn"
                    else "ತುರ್ತು ಒತ್ತಡ, ಖಚಿತ ಹಣದ ಆಮಿಷ ಅಥವಾ ಅಪಾಯಕಾರಿ .apk ಆ್ಯಪ್ ಲಿಂಕ್ ಕಂಡುಬಂದಿದೆ.",
                }
            )
            risk_score += 30
            break

    urls = re.findall(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", text, re.I)
    analyzed_urls = []
    for raw_url in urls:
        norm_url = raw_url if raw_url.startswith("http") else f"http://{raw_url}"
        parsed = urlparse(norm_url)
        host = (parsed.hostname or "").lower()
        is_official = any(host.endswith(suf) for suf in OFFICIAL_GOV_SUFFIXES)
        url_flags = []
        if not is_official:
            url_flags.append("not_gov_in_domain")
            risk_score += 20
        if any(host.endswith(tld) for tld in SUSPICIOUS_TLDS):
            url_flags.append("suspicious_tld")
            risk_score += 25
        if host in URL_SHORTENERS:
            url_flags.append("shortened_url")
            risk_score += 20
        if any(k in host for k in ("pmkisan", "gruhalakshmi", "ayushman", "sevasindhu", "karnataka", "gov")) and not is_official:
            url_flags.append("impersonation_lookalike")
            risk_score += 35

        analyzed_urls.append({"host": host, "is_official_gov_domain": is_official, "flags": url_flags})

    if any(u["flags"] for u in analyzed_urls):
        warnings.append(
            {
                "type": "suspicious_domain",
                "severity": "high",
                "message": "Contains non-government or lookalike URL(s). Always verify official links ending in .gov.in or .nic.in before entering details."
                if lang != "kn"
                else "ಸರ್ಕಾರೇತರ ಅಥವಾ ನಕಲಿ ವೆಬ್‌ಸೈಟ್ ಲಿಂಕ್ ಕಂಡುಬಂದಿದೆ. ಮಾಹಿತಿ ನೀಡುವ ಮೊದಲು .gov.in ಅಥವಾ .nic.in ಡೊಮೇನ್ ಪರಿಶೀಲಿಸಿ.",
            }
        )

    if risk_score >= 50:
        risk_level = "High Risk - Likely Scam"
    elif risk_score >= 20:
        risk_level = "Caution - Unverified Indicators Detected"
    else:
        risk_level = "No Automated Warning Signs Detected (Still Verify Manually)"

    safe_steps = (
        [
            "Do NOT click unverified links or install .apk files sent over WhatsApp/SMS.",
            "Never share Aadhaar OTP, bank OTP, UPI PIN, or pay middlemen.",
            "Verify the scheme directly on official portals (.gov.in / .nic.in) or inside SchemeSaathi's verified database.",
            "Report cyber fraud on 1930 or cybercrime.gov.in.",
        ]
        if lang != "kn"
        else [
            "ವಾಟ್ಸಾಪ್/SMS ಮೂಲಕ ಬಂದ ಅನಧಿಕೃತ ಲಿಂಕ್‌ಗಳನ್ನು ಕ್ಲಿಕ್ ಮಾಡಬೇಡಿ ಅಥವಾ .apk ಫೈಲ್ ಇನ್‌ಸ್ಟಾಲ್ ಮಾಡಬೇಡಿ.",
            "ಆಧಾರ್ OTP, ಬ್ಯಾಂಕ್ OTP ಅಥವಾ UPI PIN ಅನ್ನು ಯಾರಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.",
            "ಅಧಿಕೃತ .gov.in / .nic.in ವೆಬ್‌ಸೈಟ್ ಅಥವಾ ಸ್ಕೀಮ್‌ಸಾಥಿಯಲ್ಲಿ ಮಾಹಿತಿ ಪರಿಶೀಲಿಸಿ.",
            "ಸೈಬರ್ ವಂಚನೆ ಕಂಡುಬಂದಲ್ಲಿ 1930 ಅಥವಾ cybercrime.gov.in ಗೆ ದೂರು ನೀಡಿ.",
        ]
    )

    return {
        "risk_level": risk_level,
        "risk_score": min(risk_score, 100),
        "warnings": warnings,
        "urls_inspected_statically": analyzed_urls,
        "safe_next_steps": safe_steps,
        "disclaimer": (
            "Absence of automated warning signs does NOT guarantee a message or link is genuine or safe. Always verify with official .gov.in / .nic.in sources."
            if lang != "kn"
            else "ಯಾವುದೇ ಎಚ್ಚರಿಕೆ ಕಾಣಿಸದಿದ್ದರೂ ಲಿಂಕ್ ಸುರಕ್ಷಿತವಾಗಿದೆ ಎಂದು ಖಚಿತಪಡಿಸಲಾಗುವುದಿಲ್ಲ. ದಯವಿಟ್ಟು ಅಧಿಕೃತ .gov.in / .nic.in ತಾಣಗಳಲ್ಲಿ ಪರಿಶೀಲಿಸಿ."
        ),
    }
