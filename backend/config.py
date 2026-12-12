"""Configuration module for SchemeSaathi Flask backend."""

import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")


class Config:
    """Application configuration loaded securely from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or SECRET_KEY
    FLASK_ENV = os.getenv("FLASK_ENV", "development")

    DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "schemesaathi.db"
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = str(
        Path(os.getenv("UPLOAD_FOLDER", str(PROJECT_ROOT / "database" / "uploads"))).resolve()
    )
    MAX_UPLOAD_SIZE_BYTES = int(os.getenv("MAX_CONTENT_LENGTH_MB", "10")) * 1024 * 1024
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_BYTES + 64 * 1024
    ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5000,http://127.0.0.1:5000,capacitor://localhost,https://localhost,http://localhost",
        ).split(",")
        if origin.strip()
    ]

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    SMS_PROVIDER = os.getenv("SMS_PROVIDER", "dev").strip().lower()
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "").strip()
    OTP_EXPIRY_SECONDS = int(os.getenv("OTP_EXPIRY_SECONDS", "300"))

    SCHEME_REVIEW_INTERVAL_DAYS = int(os.getenv("SCHEME_REVIEW_INTERVAL_DAYS", "90"))
    SCHEME_REVIEW_OVERDUE_DAYS = int(os.getenv("SCHEME_REVIEW_OVERDUE_DAYS", "180"))

    TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip()
    TESSDATA_DIR = os.getenv(
        "TESSDATA_DIR",
        str(BASE_DIR / "tessdata") if (BASE_DIR / "tessdata").is_dir() else "",
    ).strip()

    CITIZEN_TOKEN_TTL = timedelta(days=7)
    GUEST_TOKEN_TTL = timedelta(hours=24)
    ADMIN_TOKEN_TTL = timedelta(hours=8)


class TestConfig(Config):
    """Configuration used during automated testing."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test-secret-key-for-schemesaathi-32bytes"
    JWT_SECRET_KEY = "test-jwt-secret-key-for-schemesaathi-32bytes"
    SMS_PROVIDER = "dev"
