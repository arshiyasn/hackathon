"""Authentication, dedicated admin/officer login, region verification & user profile routes (JWT)."""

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
from app.models import AuditLog, Municipality, PasswordResetToken, RegionWard, User
from app.schemas.auth_schema import LoginSchema, RegisterSchema, UpdateProfileSchema
from app.services.audit_service import record_audit_log
from app.services.google_auth import GoogleTokenError, verify_google_id_token
from app.services.region_service import (
    get_authorized_regions_payload,
    get_default_municipality,
    verify_citizen_home_region,
)
from app.utils.ap_districts import FIXED_COUNTRY, FIXED_STATE, canonical_ap_district
from app.utils.decorators import get_current_user
from app.utils.rate_limit import rate_limit

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

register_schema = RegisterSchema()
login_schema = LoginSchema()
update_profile_schema = UpdateProfileSchema()

MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 10


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _issue_tokens(user: User) -> tuple[str, str]:
    claims = {"role": user.role}
    if user.municipality_id is not None:
        claims["municipality_id"] = user.municipality_id
    access_token = create_access_token(identity=str(user.id), additional_claims=claims)
    refresh_token = create_refresh_token(identity=str(user.id))
    return access_token, refresh_token


def _user_response(user: User) -> dict:
    data = user.to_dict(include_regions=user.role in ("admin", "super_admin"))
    if user.role in ("admin", "super_admin"):
        data["authorized_regions"] = get_authorized_regions_payload(user)
    return data


def _authenticate_user(email: str, password: str, allowed_roles: tuple[str, ...] | None = None, expected_role: str | None = None):
    now = _utcnow()
    user = User.query.filter_by(email=email).first()
    if not user:
        return None, (jsonify({"error": "Invalid email or password."}), 401)

    if user.locked_until and user.locked_until > now:
        remaining = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        return None, (
            jsonify({"error": f"Account temporarily locked due to repeated failed attempts. Try again in {remaining} minute(s)."}),
            429,
        )

    if not user.check_password(password):
        user.failed_login_attempts = int(user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            record_audit_log(
                action="account_locked",
                entity_type="user",
                entity_id=user.id,
                actor_user_id=user.id,
                details={"email": email, "attempts": user.failed_login_attempts},
            )
        db.session.commit()
        return None, (jsonify({"error": "Invalid email or password."}), 401)

    if not user.is_active:
        return None, (jsonify({"error": "This account has been deactivated."}), 403)

    if allowed_roles and user.role not in allowed_roles:
        record_audit_log(
            action="unauthorized_portal_login_attempt",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            details={"role": user.role, "allowed_roles": list(allowed_roles)},
        )
        db.session.commit()
        return None, (
            jsonify({"error": "This account is not authorized to sign in through this portal."}),
            403,
        )

    if expected_role and user.role != expected_role:
        role_labels = {
            "citizen": "Citizen",
            "officer": "Municipal Staff / Officer",
            "admin": "Administrator",
            "super_admin": "Platform Super Administrator",
        }
        return None, (
            jsonify(
                {
                    "error": (
                        f"Role mismatch: this account is registered as {role_labels.get(user.role, user.role)}. "
                        f"Please switch to the {role_labels.get(user.role, user.role)} login option."
                    ),
                }
            ),
            403,
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.session.commit()
    return user, None


@auth_bp.post("/register")
@rate_limit(max_requests=15, window_seconds=60, key_prefix="auth_register")
def register():
    raw_body = request.get_json(silent=True) or {}

    # Reject any attempt to self-assign a privileged role during public registration
    requested_role = raw_body.get("role")
    if requested_role and str(requested_role).strip().lower() != "citizen":
        return jsonify({"error": "Public registration is only available for citizen accounts."}), 403

    clean_input = {k: v for k, v in raw_body.items() if k != "role"}
    payload = register_schema.load(clean_input)
    email = payload["email"].strip().lower()

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    # Resolve & verify citizen home Andhra Pradesh district / municipality / ward
    raw_district = payload.get("district")
    canonical_district = None
    if raw_district:
        canonical_district = canonical_ap_district(raw_district)
        if not canonical_district:
            return jsonify({"error": "CivicFix AI supports Andhra Pradesh districts only. Please choose a valid AP district."}), 400

    muni = None
    ward = None
    muni_id = payload.get("municipality_id")
    if muni_id is not None:
        muni = db.session.get(Municipality, int(muni_id))
        if not muni or not muni.is_active:
            return jsonify({"error": "Selected municipality does not exist or is inactive."}), 400
        if (muni.state or "").lower() != FIXED_STATE.lower():
            return jsonify({"error": "Only Andhra Pradesh municipalities are supported."}), 400
        if canonical_district and (muni.district or "").lower() != canonical_district.lower():
            return jsonify({"error": f"Selected municipality does not belong to {canonical_district} district."}), 400
    else:
        # Backward compatibility when an automated API client omits municipality_id
        muni = get_default_municipality()

    if payload.get("ward_id") is not None:
        ward = db.session.get(RegionWard, int(payload["ward_id"]))
        if not ward or (muni and ward.municipality_id != muni.id):
            return jsonify({"error": "Selected ward/zone does not belong to the chosen municipality."}), 400

    region_verified = False
    if muni:
        ok, verify_msg = verify_citizen_home_region(
            municipality=muni,
            postal_code=payload.get("postal_code"),
            latitude=payload.get("home_latitude"),
            longitude=payload.get("home_longitude"),
            ward=ward,
        )
        if not ok:
            return jsonify({"error": verify_msg}), 400
        region_verified = True

    user = User(
        full_name=payload["full_name"].strip(),
        email=email,
        phone=(payload.get("phone") or "").strip() or None,
        role="citizen",  # Always hardcoded — never trust client role
        municipality_id=muni.id if muni else None,
        ward_id=ward.id if ward else None,
        country=FIXED_COUNTRY,
        state=FIXED_STATE,
        district=canonical_district or (muni.district if muni else None),
        city=(payload.get("city") or (muni.city if muni else None)),
        ward_name=(payload.get("ward_name") or (ward.name if ward else None)),
        locality=(payload.get("locality") or "").strip() or None,
        residential_address=(payload.get("residential_address") or "").strip() or None,
        postal_code=(payload.get("postal_code") or "").strip() or None,
        home_latitude=payload.get("home_latitude") if payload.get("home_latitude") is not None else (muni.center_lat if muni else None),
        home_longitude=payload.get("home_longitude") if payload.get("home_longitude") is not None else (muni.center_lng if muni else None),
        region_verified=region_verified,
        region_verified_at=_utcnow() if region_verified else None,
    )
    user.set_password(payload["password"])
    db.session.add(user)
    db.session.flush()
    record_audit_log(
        action="citizen_registered",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        details={"municipality_id": user.municipality_id, "region_verified": region_verified},
    )
    db.session.commit()

    access_token, refresh_token = _issue_tokens(user)
    return (
        jsonify(
            {
                "message": "Account created and home service region verified successfully." if region_verified else "Account created successfully.",
                "access_token": access_token,
                "refresh_token": refresh_token,
                "user": _user_response(user),
            }
        ),
        201,
    )


@auth_bp.post("/login")
@rate_limit(max_requests=25, window_seconds=60, key_prefix="auth_login")
def login():
    payload = login_schema.load(request.get_json(silent=True) or {})
    user, err_resp = _authenticate_user(
        email=payload["email"].strip().lower(),
        password=payload["password"],
        expected_role=payload.get("expected_role"),
    )
    if err_resp:
        return err_resp

    access_token, refresh_token = _issue_tokens(user)
    return jsonify(
        {
            "message": "Login successful.",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": _user_response(user),
        }
    )


@auth_bp.post("/admin-login")
@rate_limit(max_requests=10, window_seconds=60, key_prefix="auth_admin_login")
def admin_login():
    """Dedicated secure administrator & super-administrator login endpoint."""
    payload = login_schema.load(request.get_json(silent=True) or {})
    user, err_resp = _authenticate_user(
        email=payload["email"].strip().lower(),
        password=payload["password"],
        allowed_roles=("admin", "super_admin"),
    )
    if err_resp:
        return err_resp

    record_audit_log(
        action="admin_login",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        details={"role": user.role},
    )
    db.session.commit()

    access_token, refresh_token = _issue_tokens(user)
    regions = get_authorized_regions_payload(user)
    return jsonify(
        {
            "message": "Administrator login successful.",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": _user_response(user),
            "authorized_regions": regions,
        }
    )


@auth_bp.post("/officer-login")
@rate_limit(max_requests=15, window_seconds=60, key_prefix="auth_officer_login")
def officer_login():
    """Dedicated secure municipal officer login endpoint."""
    payload = login_schema.load(request.get_json(silent=True) or {})
    user, err_resp = _authenticate_user(
        email=payload["email"].strip().lower(),
        password=payload["password"],
        allowed_roles=("officer",),
    )
    if err_resp:
        return err_resp

    access_token, refresh_token = _issue_tokens(user)
    return jsonify(
        {
            "message": "Officer login successful.",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": _user_response(user),
        }
    )


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity))
    if not user or not user.is_active:
        return jsonify({"error": "User not found or inactive."}), 401

    access_token, _ = _issue_tokens(user)
    return jsonify({"access_token": access_token, "user": _user_response(user)})


@auth_bp.get("/me")
@jwt_required()
def get_me():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "User not found."}), 404
    return jsonify({"user": _user_response(user)})


@auth_bp.put("/me")
@jwt_required()
def update_me():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found."}), 404

    raw_body = request.get_json(silent=True) or {}
    # Strictly forbid changing role or home region directly through profile edit
    forbidden = {"role", "municipality_id", "ward_id", "region_verified", "is_active"} & set(raw_body.keys())
    if forbidden:
        return jsonify(
            {
                "error": (
                    "Modifying role, account status, or registered home region directly is not permitted. "
                    "Use a Region Change Request to relocate your service jurisdiction."
                )
            }
        ), 403

    payload = update_profile_schema.load(raw_body)
    if "full_name" in payload:
        user.full_name = payload["full_name"].strip()
    if "phone" in payload:
        user.phone = (payload["phone"] or "").strip() or None
    if "is_available" in payload and user.role == "officer":
        user.is_available = bool(payload["is_available"])

    db.session.commit()
    return jsonify({"message": "Profile updated.", "user": _user_response(user)})


@auth_bp.post("/change-password")
@jwt_required()
def change_password():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "User not found."}), 404
    body = request.get_json(silent=True) or {}
    current_pw = body.get("current_password") or ""
    new_pw = body.get("new_password") or ""
    if not user.check_password(current_pw):
        return jsonify({"error": "Current password is incorrect."}), 401
    if len(new_pw) < 8:
        return jsonify({"error": "New password must be at least 8 characters long."}), 400
    user.set_password(new_pw)
    user.must_change_password = False
    record_audit_log(
        action="password_changed",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
    )
    db.session.commit()
    return jsonify({"message": "Password changed successfully."})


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
        expires_at = _utcnow() + timedelta(minutes=30)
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
    now = _utcnow()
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
        default_muni = get_default_municipality()
        user = User(
            full_name=full_name if len(full_name) >= 2 else email.split("@")[0],
            email=email,
            phone=None,
            role="citizen",
            municipality_id=default_muni.id if default_muni else None,
            country=default_muni.country if default_muni else None,
            state=default_muni.state if default_muni else None,
            district=default_muni.district if default_muni else None,
            city=default_muni.city if default_muni else None,
            region_verified=False,
        )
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

        if user.role in ("officer", "admin", "super_admin") and not bound_sub:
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
    access_token, refresh_token = _issue_tokens(user)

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
                "user": _user_response(user),
                "is_new_user": created_new,
            }
        ),
        201 if created_new else 200,
    )
