"""Secure backend-only Google Gemini API client with graceful fallback."""

import json
import os
import requests
from flask import current_app


def is_gemini_configured() -> bool:
    key = current_app.config.get("GEMINI_API_KEY", "") if current_app else os.getenv("GEMINI_API_KEY", "")
    return bool(key and len(key.strip()) > 10)


def call_gemini(
    system_instruction: str,
    user_prompt: str,
    temperature: float = 0.3,
    response_mime_type: str | None = None,
) -> str | None:
    """Invoke Gemini REST API on the backend. Returns text or None if unconfigured/unavailable."""
    api_key = current_app.config.get("GEMINI_API_KEY", "")
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 1024,
        },
    }
    if response_mime_type:
        payload["generationConfig"]["responseMimeType"] = response_mime_type

    try:
        resp = requests.post(
            url,
            params={"key": api_key},
            json=payload,
            timeout=15,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts).strip()
        return text or None
    except requests.RequestException:
        return None


def call_gemini_json(system_instruction: str, user_prompt: str) -> dict | None:
    raw = call_gemini(
        system_instruction=system_instruction,
        user_prompt=user_prompt,
        temperature=0.1,
        response_mime_type="application/json",
    )
    if not raw:
        return None
    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        parsed = json.loads(cleaned.strip())
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None
