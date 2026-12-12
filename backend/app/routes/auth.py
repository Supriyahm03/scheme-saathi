"""Authentication routes: Login-free Guest Sessions & Optional Mobile OTP Login."""

from datetime import datetime, timedelta, timezone
import hashlib
import os
import secrets
from flask import Blueprint, current_app, g, jsonify, request
import requests
from app.extensions import db
from app.models import CitizenProfile, CitizenUser, GuestSession, OTPRecord, UploadedDocument
from app.utils.rate_limit import rate_limit
from app.utils.security import (
    citizen_or_guest_required,
    create_token,
    generate_otp_code,
    hmac_hash,
    mask_mobile,
    normalize_mobile,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _send_sms_via_provider(mobile_10: str, otp_code: str) -> tuple[bool, str]:
    provider = current_app.config.get("SMS_PROVIDER", "dev")
    if provider == "twilio":
        sid = current_app.config.get("TWILIO_ACCOUNT_SID")
        token = current_app.config.get("TWILIO_AUTH_TOKEN")
        from_num = current_app.config.get("TWILIO_FROM_NUMBER")
        if sid and token and from_num:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
            resp = requests.post(
                url,
                auth=(sid, token),
                data={
                    "From": from_num,
                    "To": f"+91{mobile_10}",
                    "Body": f"Your SchemeSaathi verification OTP is {otp_code}. Valid for 5 minutes. Do not share with anyone.",
                },
                timeout=10,
            )
            if resp.status_code in (200, 201):
                return True, "twilio"
            return False, f"twilio_error_{resp.status_code}"
    return False, "dev"


@auth_bp.route("/guest", methods=["POST"])
def create_guest_session():
    """Create a login-free temporary guest session so citizens can use all core features immediately."""
    data = request.get_json(silent=True) or {}
    language = data.get("language", "en")
    if language not in ("en", "kn"):
        language = "en"

    raw_nonce = secrets.token_urlsafe(24)
    guest = GuestSession(
        session_token_hash=hashlib.sha256(raw_nonce.encode("utf-8")).hexdigest(),
        language=language,
        is_active=True,
        expires_at=_utcnow() + current_app.config["GUEST_TOKEN_TTL"],
    )
    db.session.add(guest)
    db.session.flush()

    token = create_token(
        {"type": "guest", "guest_id": guest.id, "nonce": raw_nonce},
        current_app.config["GUEST_TOKEN_TTL"],
    )
    guest.session_token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    profile = CitizenProfile(
        guest_session_id=guest.id,
        selected_language=language,
        consent_to_save=False,
    )
    db.session.add(profile)
    db.session.commit()

    return (
        jsonify(
            {
                "session_type": "guest",
                "token": token,
                "expires_at": guest.expires_at.isoformat(),
                "profile": profile.to_dict(),
                "notice": "Guest session active. Your details are temporary for this session unless you choose to save them.",
            }
        ),
        201,
    )


@auth_bp.route("/otp/request", methods=["POST"])
@rate_limit(max_requests=6, window_seconds=60, key_prefix="otp_req")
def request_otp():
    """Request an optional mobile OTP. Never logs or stores plaintext OTP."""
    data = request.get_json(silent=True) or {}
    mobile_10 = normalize_mobile(data.get("mobile_number", ""))
    if not mobile_10:
        return jsonify({"error": "Please enter a valid 10-digit Indian mobile number."}), 400

    mobile_digest = hmac_hash(mobile_10)
    otp_code = generate_otp_code()
    otp_digest = hmac_hash(f"{mobile_digest}:{otp_code}")

    # Invalidate earlier unused OTPs for this mobile
    OTPRecord.query.filter_by(mobile_hash=mobile_digest, used=False).update({"used": True})

    ttl = current_app.config["OTP_EXPIRY_SECONDS"]
    record = OTPRecord(
        mobile_hash=mobile_digest,
        otp_hash=otp_digest,
        attempts=0,
        used=False,
        expires_at=_utcnow() + timedelta(seconds=ttl),
    )
    db.session.add(record)
    db.session.commit()

    sent_real, mode = _send_sms_via_provider(mobile_10, otp_code)
    response_body = {
        "message": "OTP generated.",
        "mobile_masked": mask_mobile(mobile_10),
        "expires_in_seconds": ttl,
        "verification_mode": "sms_provider" if sent_real else "development_only",
    }

    if not sent_real:
        if current_app.config.get("FLASK_ENV") == "production" and current_app.config.get("SMS_PROVIDER") != "dev":
            return jsonify({"error": "SMS provider is not configured on the server."}), 503
        response_body["dev_only_notice"] = (
            "Development-only OTP mode active because no SMS provider is configured. "
            "Do not treat this as live SMS verification in production."
        )
        response_body["dev_otp"] = otp_code

    return jsonify(response_body), 200


@auth_bp.route("/otp/verify", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60, key_prefix="otp_ver")
def verify_otp():
    """Verify optional mobile OTP and return saved citizen profile or link current guest profile."""
    data = request.get_json(silent=True) or {}
    mobile_10 = normalize_mobile(data.get("mobile_number", ""))
    otp_code = str(data.get("otp", "")).strip()
    consent_to_save = bool(data.get("consent_to_save", True))

    if not mobile_10 or len(otp_code) != 6 or not otp_code.isdigit():
        return jsonify({"error": "Valid 10-digit mobile number and 6-digit OTP are required."}), 400

    mobile_digest = hmac_hash(mobile_10)
    record = (
        OTPRecord.query.filter_by(mobile_hash=mobile_digest, used=False)
        .order_by(OTPRecord.id.desc())
        .first()
    )
    if not record:
        return jsonify({"error": "No active OTP found. Please request a new OTP."}), 400

    if record.expires_at < _utcnow():
        record.used = True
        db.session.commit()
        return jsonify({"error": "OTP has expired. Please request a new OTP."}), 400

    if record.attempts >= 5:
        record.used = True
        db.session.commit()
        return jsonify({"error": "Too many incorrect OTP attempts. Please request a new OTP."}), 429

    expected_digest = hmac_hash(f"{mobile_digest}:{otp_code}")
    if not secrets.compare_digest(record.otp_hash, expected_digest):
        record.attempts += 1
        db.session.commit()
        return jsonify({"error": "Incorrect OTP. Please try again."}), 400

    record.used = True

    citizen = CitizenUser.query.filter_by(mobile_hash=mobile_digest).first()
    is_new_user = False
    if not citizen:
        is_new_user = True
        citizen = CitizenUser(
            mobile_hash=mobile_digest,
            mobile_masked=mask_mobile(mobile_10),
            is_active=True,
            consent_given=consent_to_save,
            consent_timestamp=_utcnow() if consent_to_save else None,
        )
        db.session.add(citizen)
        db.session.flush()
    elif not citizen.is_active:
        db.session.commit()
        return jsonify({"error": "This account has been disabled. Contact support."}), 403

    citizen.last_login_at = _utcnow()

    # Optional: attach active guest profile if user confirms saving
    guest_profile_id = data.get("guest_profile_id")
    if not citizen.profile:
        attached = False
        if guest_profile_id and consent_to_save:
            guest_prof = CitizenProfile.query.filter_by(id=guest_profile_id, citizen_id=None).first()
            if guest_prof:
                guest_prof.citizen_id = citizen.id
                guest_prof.guest_session_id = None
                guest_prof.consent_to_save = True
                attached = True
        if not attached:
            new_profile = CitizenProfile(
                citizen_id=citizen.id,
                selected_language=data.get("language", "en") if data.get("language") in ("en", "kn") else "en",
                consent_to_save=consent_to_save,
            )
            db.session.add(new_profile)

    db.session.commit()

    token = create_token(
        {"type": "citizen", "citizen_id": citizen.id},
        current_app.config["CITIZEN_TOKEN_TTL"],
    )

    return (
        jsonify(
            {
                "session_type": "citizen",
                "is_new_user": is_new_user,
                "token": token,
                "mobile_masked": citizen.mobile_masked,
                "profile": citizen.profile.to_dict() if citizen.profile else None,
            }
        ),
        200,
    )


@auth_bp.route("/logout", methods=["POST"])
@citizen_or_guest_required
def logout():
    if g.guest:
        g.guest.is_active = False
        db.session.commit()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/account", methods=["DELETE"])
@citizen_or_guest_required
def delete_account():
    """Permanently delete citizen account or guest session and all uploaded documents."""
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    if g.profile:
        docs = UploadedDocument.query.filter_by(profile_id=g.profile.id).all()
        for doc in docs:
            path = os.path.join(upload_dir, doc.stored_filename)
            if os.path.isfile(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    if g.citizen:
        db.session.delete(g.citizen)
    elif g.guest:
        db.session.delete(g.guest)

    db.session.commit()
    return jsonify({"message": "Your account and personal data have been permanently deleted."}), 200
