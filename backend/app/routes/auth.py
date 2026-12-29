"""Authentication & user profile routes (JWT)."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
)

from app.extensions import db
from app.models import AuditLog, PasswordResetToken, User
from app.schemas.auth_schema import LoginSchema, RegisterSchema, UpdateProfileSchema
from app.services.audit_service import record_audit_log
from app.services.google_auth import GoogleTokenError, verify_google_id_token
from app.utils.decorators import get_current_user
from app.utils.rate_limit import rate_limit

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

register_schema = RegisterSchema()
login_schema = LoginSchema()
update_profile_schema = UpdateProfileSchema()


@auth_bp.post("/register")
@rate_limit(max_requests=15, window_seconds=60, key_prefix="auth_register")
def register():
    payload = register_schema.load(request.get_json(silent=True) or {})
    email = payload["email"].strip().lower()

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(
        full_name=payload["full_name"].strip(),
        email=email,
        phone=(payload.get("phone") or "").strip() or None,
        role="citizen",
    )
    user.set_password(payload["password"])
    db.session.add(user)
    db.session.commit()

    access_token = create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )
    refresh_token = create_refresh_token(identity=str(user.id))

    return (
        jsonify(
            {
                "message": "Account created successfully.",
                "access_token": access_token,
                "refresh_token": refresh_token,
                "user": user.to_dict(),
            }
        ),
        201,
    )


@auth_bp.post("/login")
@rate_limit(max_requests=25, window_seconds=60, key_prefix="auth_login")
def login():
    payload = login_schema.load(request.get_json(silent=True) or {})
    email = payload["email"].strip().lower()

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(payload["password"]):
        return jsonify({"error": "Invalid email or password."}), 401
    if not user.is_active:
        return jsonify({"error": "This account has been deactivated."}), 403

    expected_role = payload.get("expected_role")
    if expected_role and user.role != expected_role:
        role_labels = {
            "citizen": "Citizen",
            "officer": "Municipal Staff / Officer",
            "admin": "Administrator",
        }
        return jsonify(
            {
                "error": (
                    f"Role mismatch: this account is registered as {role_labels.get(user.role, user.role)}. "
                    f"Please switch to the {role_labels.get(user.role, user.role)} login option."
                ),
            }
        ), 403

    access_token = create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify(
        {
            "message": "Login successful.",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": user.to_dict(),
        }
    )


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity))
    if not user or not user.is_active:
        return jsonify({"error": "User not found or inactive."}), 401

    access_token = create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )
    return jsonify({"access_token": access_token, "user": user.to_dict()})


@auth_bp.get("/me")
@jwt_required()
def get_me():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found."}), 404
    return jsonify({"user": user.to_dict()})


@auth_bp.put("/me")
@jwt_required()
def update_me():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found."}), 404

    payload = update_profile_schema.load(request.get_json(silent=True) or {})
    if "full_name" in payload:
        user.full_name = payload["full_name"].strip()
    if "phone" in payload:
        user.phone = (payload["phone"] or "").strip() or None

    db.session.commit()
    return jsonify({"message": "Profile updated.", "user": user.to_dict()})


@auth_bp.post("/forgot-password")
@rate_limit(max_requests=10, window_seconds=60, key_prefix="auth_forgot")
def forgot_password():
    """Create a hashed expiring reset token without enumerating accounts or leaking tokens."""
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400

    user = User.query.filter_by(email=email, is_active=True).first()
    if user:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
        db.session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=expires_at,
            )
        )
        record_audit_log(
            action="password_reset_requested",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            details={"email": email},
        )
        db.session.commit()

    return jsonify(
        {
            "message": (
                "If an active account matches that email, a password reset request has been logged. "
                "Automated SMTP email delivery is not configured in this local environment; "
                "please contact a municipal administrator to issue a temporary password if needed."
            ),
            "email_delivery_configured": False,
        }
    )


@auth_bp.post("/reset-password")
@rate_limit(max_requests=10, window_seconds=60, key_prefix="auth_reset")
def reset_password():
    """Consume a valid expiring reset token and update password."""
    body = request.get_json(silent=True) or {}
    raw_token = (body.get("token") or "").strip()
    new_password = body.get("new_password") or ""
    if not raw_token or len(new_password) < 6:
        return jsonify({"error": "A valid token and password (min 6 characters) are required."}), 400

    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    row = PasswordResetToken.query.filter_by(token_hash=token_hash, used_at=None).first()
    if not row or row.expires_at < now:
        return jsonify({"error": "Invalid or expired password reset token."}), 400

    user = db.session.get(User, row.user_id)
    if not user or not user.is_active:
        return jsonify({"error": "Account unavailable."}), 400

    user.set_password(new_password)
    user.must_change_password = False
    row.used_at = now
    record_audit_log(
        action="password_reset_completed",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
    )
    db.session.commit()
    return jsonify({"message": "Password has been reset. You can now sign in."})


def _get_bound_google_sub(user_id: int) -> str | None:
    """Look up previously bound Google subject ID from immutable audit history."""
    logs = (
        AuditLog.query.filter(
            AuditLog.entity_type == "user",
            AuditLog.entity_id == str(user_id),
            AuditLog.action.in_(("google_register", "google_login")),
        )
        .order_by(AuditLog.created_at.asc())
        .all()
    )
    for entry in logs:
        sub = (entry.details or {}).get("google_sub")
        if sub:
            return str(sub)
    return None


@auth_bp.get("/google/config")
def google_auth_config():
    """Return non-secret Google OAuth readiness state and public Web Client ID."""
    client_id = (current_app.config.get("GOOGLE_CLIENT_ID") or "").strip()
    is_placeholder = (
        not client_id
        or client_id.startswith("your-google-oauth-client-id")
        or client_id.startswith("replace-with-")
    )
    return jsonify(
        {
            "configured": not is_placeholder,
            "client_id": None if is_placeholder else client_id,
        }
    )


@auth_bp.post("/google")
@rate_limit(max_requests=20, window_seconds=60, key_prefix="auth_google")
def google_login():
    """Verify a Google ID token and issue standard CivicFix AI JWT tokens."""
    client_id = (current_app.config.get("GOOGLE_CLIENT_ID") or "").strip()
    if (
        not client_id
        or client_id.startswith("your-google-oauth-client-id")
        or client_id.startswith("replace-with-")
    ):
        return (
            jsonify(
                {
                    "error": (
                        "Google Sign-In is not configured on the server. "
                        "Set GOOGLE_CLIENT_ID in backend/.env to enable real Google OAuth."
                    ),
                    "configured": False,
                }
            ),
            503,
        )

    body = request.get_json(silent=True) or {}
    credential = (body.get("credential") or body.get("id_token") or "").strip()
    expected_role = body.get("expected_role")
    if expected_role is not None and expected_role not in ("citizen", "officer", "admin"):
        return jsonify({"error": "Invalid account type specified."}), 400

    try:
        claims = verify_google_id_token(credential, expected_client_id=client_id)
    except GoogleTokenError as exc:
        return jsonify({"error": str(exc)}), 401

    google_sub = claims["sub"]
    email = claims["email"]
    full_name = claims["name"]
    role_labels = {
        "citizen": "Citizen",
        "officer": "Municipal Staff / Officer",
        "admin": "Administrator",
    }

    user = User.query.filter_by(email=email).first()
    created_new = False

    if user is None:
        # Never trust any role supplied by the client; new Google users are strictly citizens.
        if expected_role and expected_role != "citizen":
            return (
                jsonify(
                    {
                        "error": (
                            f"No {role_labels.get(expected_role, expected_role)} account is "
                            "registered with this Google email. Switch to Citizen to register."
                        )
                    }
                ),
                403,
            )
        user = User(
            full_name=full_name if len(full_name) >= 2 else email.split("@")[0],
            email=email,
            phone=None,
            role="citizen",
        )
        # Assign an unusable random high-entropy password hash (cannot be guessed)
        user.set_password(secrets.token_urlsafe(48))
        db.session.add(user)
        db.session.flush()
        created_new = True
        record_audit_log(
            action="google_register",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            details={"google_sub": google_sub, "email": email, "role": "citizen"},
        )
    else:
        if not user.is_active:
            return jsonify({"error": "This account has been deactivated."}), 403

        if expected_role and user.role != expected_role:
            return (
                jsonify(
                    {
                        "error": (
                            f"Role mismatch: this account is registered as "
                            f"{role_labels.get(user.role, user.role)}. Please switch to the "
                            f"{role_labels.get(user.role, user.role)} login option."
                        )
                    }
                ),
                403,
            )

        # Prevent hijacking an already-linked account with a different Google subject ID
        bound_sub = _get_bound_google_sub(user.id)
        if bound_sub and bound_sub != google_sub:
            return (
                jsonify(
                    {
                        "error": (
                            "This account is already linked to a different Google identity "
                            "and cannot be signed in with this Google account."
                        )
                    }
                ),
                403,
            )

        # Disallow insecure automatic email-based linking for privileged staff/admin accounts
        # that have never been explicitly linked to this Google identity before.
        if user.role in ("officer", "admin") and not bound_sub:
            return (
                jsonify(
                    {
                        "error": (
                            "For security, Staff and Administrator accounts must sign in with "
                            "email and password."
                        )
                    }
                ),
                403,
            )

        record_audit_log(
            action="google_login",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            details={"google_sub": google_sub, "email": email, "role": user.role},
        )

    db.session.commit()

    access_token = create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )
    refresh_token = create_refresh_token(identity=str(user.id))

    return (
        jsonify(
            {
                "message": (
                    "Google account registered and signed in."
                    if created_new
                    else "Signed in with Google successfully."
                ),
                "access_token": access_token,
                "refresh_token": refresh_token,
                "user": user.to_dict(),
                "is_new_user": created_new,
            }
        ),
        201 if created_new else 200,
    )
