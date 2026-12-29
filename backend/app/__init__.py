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
from app.routes.feedback import feedback_bp
from app.routes.health import health_bp
from app.routes.notifications import notifications_bp
from app.routes.regions import regions_bp, super_admin_bp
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
    cors_origins = [
        str(origin).strip().rstrip("/")
        for origin in app.config.get("CORS_ORIGINS", [])
        if str(origin).strip() and str(origin).strip() != "*"
    ]
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": cors_origins,
                "allow_headers": ["Authorization", "Content-Type", "X-Active-Region-Id"],
                "expose_headers": ["Content-Disposition"],
                "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            },
            r"/uploads/*": {
                "origins": cors_origins,
                "allow_headers": ["Authorization", "Content-Type", "X-Active-Region-Id"],
                "expose_headers": ["Content-Disposition"],
                "methods": ["GET", "OPTIONS"],
            },
        },
        supports_credentials=True,
    )

    # Ensure models are imported for Flask-Migrate / Alembic metadata discovery
    with app.app_context():
        from app import models  # noqa: F401

    # Register blueprints
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(regions_bp)
    app.register_blueprint(super_admin_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(uploads_bp)
    app.register_blueprint(departments_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(admin_platform_bp)
    app.register_blueprint(feedback_bp)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-XSS-Protection", "1; mode=block")
        return response

    register_error_handlers(app)
    register_jwt_error_handlers(jwt)

    # Start background SLA monitoring thread (auto-skipped in TESTING or outer reloader parent)
    from app.services.sla_scheduler import start_sla_scheduler
    start_sla_scheduler(app)

    @app.cli.command("run-sla-check")
    def run_sla_check_command():
        """Execute one 5-stage SLA monitoring and escalation pass (for external cron/Task Scheduler)."""
        from app.services.sla_service import run_sla_monitoring_cycle

        summary = run_sla_monitoring_cycle()
        print(f"SLA check complete: {summary}")

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed Andhra Pradesh base structure while preserving existing accounts and complaints."""
        from app.services.seed_service import seed_database

        summary = seed_database()
        print(f"Seed complete: {summary}")

    @app.cli.command("create-super-admin")
    def create_super_admin_command():
        """Securely provision a platform super-administrator via interactive hidden prompt."""
        import getpass
        from app.models import User

        full_name = input("Full name: ").strip()
        email = input("Email address: ").strip().lower()
        if not full_name or "@" not in email:
            print("Error: valid full name and email are required.")
            return
        if User.query.filter_by(email=email).first():
            print("Error: an account with that email already exists.")
            return
        password = getpass.getpass("Password (min 12 chars): ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm or len(password) < 12:
            print("Error: passwords must match and be at least 12 characters.")
            return
        user = User(
            full_name=full_name,
            email=email,
            role="super_admin",
            country="India",
            state="Andhra Pradesh",
            designation="Platform Super Administrator",
            region_verified=True,
            must_change_password=False,
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        print(f"Super-administrator provisioned securely for {email}.")

    @app.cli.command("provision-admin")
    def provision_admin_command():
        """Securely provision a district/municipality admin with a strong unique temporary password."""
        import secrets
        import string
        from app.models import AdminRegionPermission, Municipality, User

        full_name = input("Admin full name: ").strip()
        email = input("Admin official email: ").strip().lower()
        muni_code = input("Authorized AP municipality code (e.g. KPM): ").strip().upper()
        if not full_name or "@" not in email or not muni_code:
            print("Error: full name, email, and municipality code are required.")
            return
        if User.query.filter_by(email=email).first():
            print("Error: an account with that email already exists.")
            return
        muni = Municipality.query.filter_by(code=muni_code, state="Andhra Pradesh", is_active=True).first()
        if not muni:
            print(f"Error: active Andhra Pradesh municipality '{muni_code}' not found.")
            return
        pool = string.ascii_letters + string.digits + "@#$%&*!"
        temp_pw = "".join(secrets.choice(pool) for _ in range(16))
        admin = User(
            full_name=full_name,
            email=email,
            role="admin",
            municipality_id=muni.id,
            country="India",
            state="Andhra Pradesh",
            district=muni.district,
            city=muni.city,
            designation="Municipal Administrator",
            region_verified=True,
            must_change_password=True,
            is_active=True,
        )
        admin.set_password(temp_pw)
        db.session.add(admin)
        db.session.flush()
        db.session.add(
            AdminRegionPermission(
                admin_user_id=admin.id,
                municipality_id=muni.id,
                ward_id=None,
                permission_level="full",
            )
        )
        db.session.commit()
        print(f"Provisioned admin for {muni.name} ({muni.district} District). First-login password change is REQUIRED.")
        print(f"One-time initial password (deliver privately, never commit or share publicly): {temp_pw}")

    return app
