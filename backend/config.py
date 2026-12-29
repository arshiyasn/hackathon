"""Configuration classes for the CivicFix AI Flask backend."""

import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _normalize_database_url(url: str) -> str:
    """Normalize provider-supplied PostgreSQL URLs for SQLAlchemy 2.x."""
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _build_mysql_uri() -> str:
    """Build a SQLAlchemy database URI from environment variables (PostgreSQL / MySQL / SQLite)."""
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return _normalize_database_url(explicit_url.strip())

    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3306")
    name = os.getenv("DB_NAME", "civicfix_kuppam")
    user = quote_plus(os.getenv("DB_USER", "root"))
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"


def _resolve_upload_folder() -> str:
    raw = os.getenv("UPLOAD_FOLDER", "uploads/complaints").strip()
    path = Path(raw)
    if path.is_absolute():
        return str(path)
    return str(BASE_DIR / path)


DEFAULT_DEV_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)

PRODUCTION_FRONTEND_ORIGINS = (
    "https://frontend-arshiya15.vercel.app",
    "https://frontend-vert-iota-6rb3lo5z7e.vercel.app",
)


def _normalize_cors_origin(raw: str) -> str:
    return raw.strip().strip('"').strip("'").rstrip("/")


def _build_cors_origins() -> list[str]:
    env_raw = os.getenv("CORS_ORIGINS", "")
    parsed = [_normalize_cors_origin(o) for o in env_raw.split(",") if _normalize_cors_origin(o)]
    candidates = parsed if parsed else list(DEFAULT_DEV_CORS_ORIGINS)

    # Always allow the verified production Vercel origins (no wildcards with credentials)
    merged: list[str] = []
    for origin in [*candidates, *PRODUCTION_FRONTEND_ORIGINS]:
        if origin == "*" or origin in merged:
            continue
        merged.append(origin)
    return merged


class BaseConfig:
    """Shared base configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-secret-key")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-only-change-jwt-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "60"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "7"))
    )
    JWT_TOKEN_LOCATION = ["headers"]

    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    CORS_ORIGINS = _build_cors_origins()

    UPLOAD_FOLDER = _resolve_upload_folder()
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", "10")) * 1024 * 1024

    AI_CONFIDENCE_THRESHOLD = float(os.getenv("AI_CONFIDENCE_THRESHOLD", "0.65"))
    AI_DUPLICATE_HASH_DISTANCE = int(os.getenv("AI_DUPLICATE_HASH_DISTANCE", "8"))
    AI_DUPLICATE_RADIUS_METERS = int(os.getenv("AI_DUPLICATE_RADIUS_METERS", "150"))
    AI_MODEL_MODE = os.getenv("AI_MODEL_MODE", "hybrid")

    # Google OAuth 2.0 (leave blank to disable until configured)
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

    # Background SLA monitoring scheduler
    SLA_SCHEDULER_ENABLED = os.getenv("SLA_SCHEDULER_ENABLED", "1").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    SLA_CHECK_INTERVAL_SECONDS = max(
        15, int(os.getenv("SLA_CHECK_INTERVAL_SECONDS", "60"))
    )

    DEFAULT_MUNICIPALITY = "Kuppam"
    DEFAULT_CENTER_LAT = 12.7488
    DEFAULT_CENTER_LNG = 78.3422


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "TEST_DATABASE_URL", "sqlite:///:memory:"
    )


class ProductionConfig(BaseConfig):
    DEBUG = False

    @classmethod
    def validate_secrets(cls) -> None:
        insecure_defaults = {
            "",
            "dev-only-change-secret-key",
            "dev-only-change-jwt-secret",
            "replace-with-a-strong-random-secret-key",
            "replace-with-a-strong-random-jwt-secret",
        }
        secret = os.getenv("SECRET_KEY", "")
        jwt_secret = os.getenv("JWT_SECRET_KEY", "")
        if secret in insecure_defaults or len(secret) < 32:
            raise RuntimeError(
                "ProductionConfig requires SECRET_KEY env var of at least 32 characters."
            )
        if jwt_secret in insecure_defaults or len(jwt_secret) < 32:
            raise RuntimeError(
                "ProductionConfig requires JWT_SECRET_KEY env var of at least 32 characters."
            )
        db_url = os.getenv("DATABASE_URL", "").strip()
        if not db_url:
            raise RuntimeError(
                "ProductionConfig requires DATABASE_URL pointing to a production PostgreSQL database."
            )
        if db_url.lower().startswith("sqlite:"):
            raise RuntimeError(
                "ProductionConfig does not allow SQLite as the production database."
            )


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
