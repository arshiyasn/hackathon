"""Health check endpoint."""

from flask import Blueprint, jsonify
from sqlalchemy import text

from app.ai.clip_classifier import CLIPClassifier
from app.ai.nlp_classifier import SKLEARN_AVAILABLE
from app.extensions import db

health_bp = Blueprint("health", __name__, url_prefix="/api")


def _is_clip_ready() -> bool:
    if not CLIPClassifier().enabled:
        return False
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401

        return True
    except ImportError:
        return False


@health_bp.get("/health")
def health_check():
    db_ok = True
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    from app.services.sla_scheduler import get_scheduler_status

    clip_status = _is_clip_ready()
    scheduler = get_scheduler_status()
    scheduler["mode"] = "in_process_thread" if scheduler.get("enabled") else "external_worker"
    return jsonify(
        {
            "status": "ok" if db_ok else "degraded",
            "service": "CivicFix AI Backend",
            "region": "Andhra Pradesh",
            "database_connected": db_ok,
            "sla_scheduler": scheduler,
            "ai_capabilities": {
                "sklearn_tfidf_logreg": SKLEARN_AVAILABLE,
                "clip_enabled": clip_status,
                "clip_model": "openai/clip-vit-base-patch32",
            },
        }
    ), (200 if db_ok else 503)
