"""Flask application factory for CivicFix AI."""

import os
from pathlib import Path

from flask import Flask

from app.extensions import cors, db, jwt, migrate
from app.routes.admin_platform import admin_platform_bp
from app.routes.analytics import analytics_bp
from app.routes.auth import auth_bp
from app.routes.complaints import complaints_bp, uploads_bp
from app.routes.departments import departments_bp
from app.routes.health import health_bp
from app.routes.notifications import notifications_bp
from app.routes.staff import staff_bp
from app.utils.errors import register_error_handlers, register_jwt_error_handlers
from config import CONFIG_MAP


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)

    env_name = config_name or os.getenv("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["default"])
    if hasattr(config_cls, "validate_secrets"):
        config_cls.validate_secrets()
    app.config.from_object(config_cls)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Register extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", ["*"])}},
        supports_credentials=True,
    )

    # Ensure models are imported for Flask-Migrate / Alembic metadata discovery
    with app.app_context():
        from app import models  # noqa: F401

    # Register blueprints
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(uploads_bp)
    app.register_blueprint(departments_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(admin_platform_bp)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    register_error_handlers(app)
    register_jwt_error_handlers(jwt)

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed Kuppam departments, demo accounts, and sample complaints."""
        from app.services.seed_service import seed_database

        summary = seed_database()
        print(f"Seed complete: {summary}")

    return app
