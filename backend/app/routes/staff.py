"""Administrator-only Staff Management routes."""

import secrets
import string

from flask import Blueprint, jsonify, request
from sqlalchemy import or_

from app.extensions import db
from app.models import Department, User
from app.schemas.staff_schema import (
    StaffCreateSchema,
    StaffStatusSchema,
    StaffUpdateSchema,
)
from app.utils.decorators import role_required

staff_bp = Blueprint("staff", __name__, url_prefix="/api/admin/staff")

create_schema = StaffCreateSchema()
update_schema = StaffUpdateSchema()
status_schema = StaffStatusSchema()


def generate_temporary_password(length: int = 14) -> str:
    """Generate a cryptographically secure temporary password."""
    alphabet_upper = string.ascii_uppercase
    alphabet_lower = string.ascii_lowercase
    alphabet_digits = string.digits
    alphabet_symbols = "@#$%&*!"
    all_chars = alphabet_upper + alphabet_lower + alphabet_digits + alphabet_symbols

    # Guarantee at least one character from each class
    password_chars = [
        secrets.choice(alphabet_upper),
        secrets.choice(alphabet_lower),
        secrets.choice(alphabet_digits),
        secrets.choice(alphabet_symbols),
    ]
    password_chars.extend(secrets.choice(all_chars) for _ in range(max(4, length - 4)))
    secrets.SystemRandom().shuffle(password_chars)
    return "".join(password_chars)


def _get_officer_or_none(staff_id: int) -> User | None:
    user = db.session.get(User, staff_id)
    if not user or user.role != "officer":
        return None
    return user


@staff_bp.get("")
@role_required("admin")
def list_staff():
    query = User.query.filter_by(role="officer")

    if dept_id := request.args.get("department_id"):
        try:
            query = query.filter(User.department_id == int(dept_id))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid department_id filter."}), 400

    if active_param := request.args.get("is_active"):
        lowered = active_param.strip().lower()
        if lowered in ("1", "true", "yes"):
            query = query.filter(User.is_active.is_(True))
        elif lowered in ("0", "false", "no"):
            query = query.filter(User.is_active.is_(False))

    if search := (request.args.get("search") or "").strip():
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
                User.phone.ilike(pattern),
                User.designation.ilike(pattern),
            )
        )

    officers = query.order_by(User.created_at.desc()).all()
    return jsonify({"staff": [u.to_dict() for u in officers], "total": len(officers)})


@staff_bp.get("/<int:staff_id>")
@role_required("admin")
def get_staff(staff_id: int):
    officer = _get_officer_or_none(staff_id)
    if not officer:
        return jsonify({"error": "Staff account not found."}), 404
    return jsonify({"staff": officer.to_dict()})


@staff_bp.post("")
@role_required("admin")
def create_staff():
    payload = create_schema.load(request.get_json(silent=True) or {})
    email = payload["email"].strip().lower()

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    department = db.session.get(Department, payload["department_id"])
    if not department or not department.is_active:
        return jsonify({"error": "Selected department does not exist or is inactive."}), 404

    temp_password = (payload.get("temporary_password") or "").strip() or generate_temporary_password()

    officer = User(
        full_name=payload["full_name"].strip(),
        email=email,
        phone=(payload.get("phone") or "").strip() or None,
        role="officer",  # Always hardcoded — staff cannot self-assign admin
        department_id=department.id,
        designation=payload["designation"].strip(),
        must_change_password=True,
        is_active=True,
    )
    officer.set_password(temp_password)
    db.session.add(officer)
    db.session.commit()

    return (
        jsonify(
            {
                "message": "Staff account created successfully.",
                "staff": officer.to_dict(),
                # Returned once at creation time so the admin can deliver it securely
                "temporary_password": temp_password,
            }
        ),
        201,
    )


@staff_bp.put("/<int:staff_id>")
@staff_bp.patch("/<int:staff_id>")
@role_required("admin")
def update_staff(staff_id: int):
    officer = _get_officer_or_none(staff_id)
    if not officer:
        return jsonify({"error": "Staff account not found."}), 404

    payload = update_schema.load(request.get_json(silent=True) or {})

    if "department_id" in payload:
        department = db.session.get(Department, payload["department_id"])
        if not department or not department.is_active:
            return jsonify({"error": "Selected department does not exist or is inactive."}), 404
        officer.department_id = department.id

    if "full_name" in payload:
        officer.full_name = payload["full_name"].strip()
    if "phone" in payload:
        officer.phone = (payload["phone"] or "").strip() or None
    if "designation" in payload:
        officer.designation = payload["designation"].strip()
    if "is_active" in payload:
        officer.is_active = bool(payload["is_active"])

    db.session.commit()
    return jsonify({"message": "Staff account updated.", "staff": officer.to_dict()})


@staff_bp.patch("/<int:staff_id>/status")
@role_required("admin")
def toggle_staff_status(staff_id: int):
    officer = _get_officer_or_none(staff_id)
    if not officer:
        return jsonify({"error": "Staff account not found."}), 404

    payload = status_schema.load(request.get_json(silent=True) or {})
    officer.is_active = bool(payload["is_active"])
    db.session.commit()

    label = "activated" if officer.is_active else "deactivated"
    return jsonify({"message": f"Staff account {label}.", "staff": officer.to_dict()})


@staff_bp.post("/<int:staff_id>/reset-password")
@role_required("admin")
def reset_staff_password(staff_id: int):
    officer = _get_officer_or_none(staff_id)
    if not officer:
        return jsonify({"error": "Staff account not found."}), 404

    temp_password = generate_temporary_password()
    officer.set_password(temp_password)
    officer.must_change_password = True
    db.session.commit()

    return jsonify(
        {
            "message": "Temporary password regenerated.",
            "staff": officer.to_dict(),
            "temporary_password": temp_password,
        }
    )
