"""AI Conversational Assistant, Voice Registration, Read-Back, and Scam Alert routes."""

import json
import secrets
from flask import Blueprint, g, jsonify, request
from app.ai.assistant import (
    build_profile_readback,
    get_first_greeting_and_question,
    process_chat_turn,
)
from app.ai.language import detect_language
from app.extensions import db
from app.models import ConversationMessage, ConversationSession
from app.services.scam_detector import analyze_suspicious_message
from app.utils.security import citizen_or_guest_required, sanitize_text

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


def _get_or_create_session(session_key: str | None, profile, language: str = "en", mode: str = "assistant"):
    session = None
    if session_key:
        session = ConversationSession.query.filter_by(session_key=session_key, profile_id=profile.id).first()
    if not session:
        session = ConversationSession(
            session_key=session_key or secrets.token_urlsafe(16),
            profile_id=profile.id,
            language=language if language in ("en", "kn") else "en",
            mode=mode,
        )
        db.session.add(session)
        db.session.flush()
    return session


@ai_bp.route("/detect-language", methods=["POST"])
def detect_lang_endpoint():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    fallback = data.get("fallback", "en")
    lang, conf, reason = detect_language(text, fallback=fallback)
    return jsonify({"language": lang, "confidence": conf, "reason": reason}), 200


@ai_bp.route("/registration/start", methods=["POST"])
@citizen_or_guest_required
def start_voice_registration():
    """Start voice-first registration and return exact greeting + first question for display AND TTS."""
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    data = request.get_json(silent=True) or {}
    lang = data.get("language") or g.profile.selected_language or "en"
    if lang not in ("en", "kn"):
        lang = "en"

    g.profile.selected_language = lang
    session = _get_or_create_session(data.get("session_key"), g.profile, language=lang, mode="registration")
    session.mode = "registration"
    session.language = lang
    ctx = session.get_context()
    ctx["expected_field"] = "full_name"
    ctx["awaiting_confirmation"] = False
    session.set_context(ctx)

    first_prompt = get_first_greeting_and_question(lang)
    msg = ConversationMessage(
        session_id=session.id,
        sender="assistant",
        message_text=first_prompt,
        language=lang,
        intent="first_question_greeting",
    )
    db.session.add(msg)
    db.session.commit()

    return (
        jsonify(
            {
                "session_key": session.session_key,
                "language": lang,
                "speech_lang_code": "kn-IN" if lang == "kn" else "en-IN",
                "first_question": first_prompt,
                "expected_field": "full_name",
                "profile": g.profile.to_dict(),
            }
        ),
        200,
    )


@ai_bp.route("/chat", methods=["POST"])
@citizen_or_guest_required
def chat():
    """Unified endpoint for both registration turns and natural Kannada/English assistant conversations."""
    if not g.profile:
        return jsonify({"error": "Profile session required."}), 400
    data = request.get_json(silent=True) or {}
    user_text = sanitize_text(data.get("message", ""), 1500)
    if not user_text:
        return jsonify({"error": "Message cannot be empty."}), 400

    requested_lang = data.get("language")
    mode = data.get("mode")
    session = _get_or_create_session(
        data.get("session_key"),
        g.profile,
        language=requested_lang or g.profile.selected_language or "en",
        mode=mode or "assistant",
    )
    if mode in ("registration", "assistant"):
        session.mode = mode

    user_msg = ConversationMessage(
        session_id=session.id,
        sender="user",
        message_text=user_text,
        language=requested_lang or session.language,
    )
    db.session.add(user_msg)

    result = process_chat_turn(
        session=session,
        profile=g.profile,
        user_text=user_text,
        requested_lang=requested_lang,
        mode=mode,
    )

    assistant_msg = ConversationMessage(
        session_id=session.id,
        sender="assistant",
        message_text=result["reply"],
        language=result["language"],
        intent=result.get("intent"),
        extracted_data_json=json.dumps(result.get("extracted_data", {})),
    )
    db.session.add(assistant_msg)
    db.session.commit()

    result["session_key"] = session.session_key
    result["speech_lang_code"] = "kn-IN" if result["language"] == "kn" else "en-IN"
    return jsonify(result), 200


@ai_bp.route("/readback", methods=["GET"])
@citizen_or_guest_required
def get_readback():
    if not g.profile:
        return jsonify({"error": "Profile not found."}), 404
    lang = request.args.get("language") or g.profile.selected_language or "en"
    if lang not in ("en", "kn"):
        lang = "en"
    text = build_profile_readback(g.profile, lang)
    return (
        jsonify(
            {
                "readback_text": text,
                "language": lang,
                "speech_lang_code": "kn-IN" if lang == "kn" else "en-IN",
                "profile": g.profile.to_dict(),
            }
        ),
        200,
    )


@ai_bp.route("/history/<session_key>", methods=["GET"])
@citizen_or_guest_required
def get_history(session_key: str):
    session = ConversationSession.query.filter_by(session_key=session_key, profile_id=g.profile.id).first()
    if not session:
        return jsonify({"messages": []}), 200
    return jsonify({"session_key": session.session_key, "language": session.language, "messages": [m.to_dict() for m in session.messages]}), 200


@ai_bp.route("/scam-check", methods=["POST"])
def scam_check():
    """Analyze suspicious message or link without opening or executing it (Section 24)."""
    data = request.get_json(silent=True) or {}
    content = sanitize_text(data.get("content", ""), 3000)
    lang = data.get("language", "en")
    if not content:
        return jsonify({"error": "Please paste a message or URL to check."}), 400
    result = analyze_suspicious_message(content, lang=lang)
    return jsonify(result), 200
