"""Application configuration.

Values come from environment variables (loaded from .env by python-dotenv
in the application factory). Secrets are never hard-coded here.
"""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")

    # SQLite database lives in the instance folder, outside static/.
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + (BASE_DIR / "instance" / "rehab.db").as_posix()
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Private files (patient images, qualification documents): never under static/.
    PRIVATE_UPLOAD_DIR = BASE_DIR / "private_uploads"
    ASSESSMENT_UPLOAD_DIR = PRIVATE_UPLOAD_DIR / "assessments"
    QUALIFICATION_UPLOAD_DIR = PRIVATE_UPLOAD_DIR / "qualifications"
        # Public reference images for the exercise library (admin-managed).
    EXERCISE_MEDIA_DIR = BASE_DIR / "app" / "static" / "media" / "exercises"

    # Upload limits (enforced again in services/uploads.py later).
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB per request
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}
    ALLOWED_DOCUMENT_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

    # Session and cookie security.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False  # True in production (HTTPS only)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # CSRF (Flask-WTF)
    WTF_CSRF_ENABLED = True


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "testing-only-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False  # forms are tested without tokens


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}