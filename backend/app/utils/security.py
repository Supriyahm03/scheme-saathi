"""Security, hashing, JWT token, and masking helpers."""

from datetime import datetime, timezone
from functools import wraps
import hashlib
import hmac
import re
import secrets
from flask import current_app, g, jsonify, request
import jwt
from app.models import AdminUser, CitizenProfile, CitizenUser, GuestSession


def hmac_hash(value: str) -> str:
    secret = current_app.config["SECRET_KEY"].encode("utf-8")
    return hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()


def normalize_mobile(mobile: str) -> str:
    digits = re.sub(r"\D", "", mobile or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 10 and digits[0] in "6789":
        return digits
    return ""


def mask_mobile(mobile_10: str) -> str:
    if len(mobile_10) < 4:
        return "****"
    return f"XXXXXX{mobile_10[-4:]}"


def generate_otp_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def create_token(payload: dict, ttl_delta) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        **payload,
        "iat": now,
        "exp": now + ttl_delta,
    }
    return jwt.encode(claims, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def extract_bearer_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    guest_header = request.headers.get("X-Guest-Token", "").strip()
    return guest_header or None


def resolve_citizen_or_guest():
    """Resolve authenticated citizen or active guest session from token headers."""
    token = extract_bearer_token()
    if not token:
        return None, None, None

    claims = decode_token(token)
    if not claims:
        return None, None, None

    role = claims.get("type")
    if role == "citizen":
        citizen = CitizenUser.query.filter_by(id=claims.get("citizen_id"), is_active=True).first()
        if not citizen:
            return None, None, None
        return citizen, None, citizen.profile

    if role == "guest":
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        guest = GuestSession.query.filter_by(
            id=claims.get("guest_id"), session_token_hash=token_hash, is_active=True
        ).first()
        if not guest:
            return None, None, None
        if guest.expires_at < datetime.now(timezone.utc).replace(tzinfo=None):
            return None, None, None
        return None, guest, guest.profile

    return None, None, None


def citizen_or_guest_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        citizen, guest, profile = resolve_citizen_or_guest()
        if not citizen and not guest:
            return jsonify({"error": "Valid guest or citizen session token required."}), 401
        g.citizen = citizen
        g.guest = guest
        g.profile = profile
        return fn(*args, **kwargs)

    return wrapper


def admin_required(roles=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return jsonify({"error": "Administrator authentication required."}), 401
            token = auth_header[7:].strip()
            claims = decode_token(token)
            if not claims or claims.get("type") != "admin":
                return jsonify({"error": "Invalid or expired administrator token."}), 401
            admin = AdminUser.query.filter_by(id=claims.get("admin_id"), is_active=True).first()
            if not admin:
                return jsonify({"error": "Administrator account not found or inactive."}), 401
            if roles and admin.role not in roles:
                return jsonify({"error": "Insufficient administrator permissions."}), 403
            g.admin = admin
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def sanitize_text(value: str | None, max_len: int = 500) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value)).strip()
    return cleaned[:max_len]
