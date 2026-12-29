"""Administrator-only Staff/Officer Management routes scoped by authorized municipality."""

import secrets
import string

from flask import Blueprint, jsonify, request
from sqlalchemy import or_

from app.extensions import db
from app.models import Complaint, Department, RegionWard, User
from app.schemas.staff_schema import (
    StaffCreateSchema,
    StaffStatusSchema,
    StaffUpdateSchema,
)
from app.services.audit_service import record_audit_log
from app.services.queue_service import ACTIVE_QUEUE_STATUSES
from app.services.region_service import (
    get_authorized_municipality_ids,
    resolve_admin_active_municipality_id,
)
from app.utils.decorators import get_current_user, role_required

staff_bp = Blueprint("staff", __name__, url_prefix="/api/admin/staff")

create_schema = StaffCreateSchema()
update_schema = StaffUpdateSchema()
status_schema = StaffStatusSchema()


def generate_temporary_password(length: int = 14) -> str:
    alphabet_upper = string.ascii_uppercase
    alphabet_lower = string.ascii_lowercase
    alphabet_digits = string.digits
    alphabet_symbols = "@#$%&*!"
    all_chars = alphabet_upper + alphabet_lower + alphabet_digits + alphabet_symbols

    password_chars = [
        secrets.choice(alphabet_upper),
        secrets.choice(alphabet_lower),
        secrets.choice(alphabet_digits),
        secrets.choice(alphabet_symbols),
    ]
    password_chars.extend(secrets.choice(all_chars) for _ in range(max(4, length - 4)))
    secrets.SystemRandom().shuffle(password_chars)
    return "".join(password_chars)


def _get_officer_or_none(staff_id: int, actor: User | None = None) -> tuple[User | None, str | None]:
    user = db.session.get(User, staff_id)
    if not user or user.role != "officer":
        return None, "Staff account not found."
    if actor and actor.role == "admin":
        allowed = get_authorized_municipality_ids(actor) or []
        if user.municipality_id not in allowed:
            return None, "Access denied: officer belongs to an unauthorized region."
    return user, None


def _enrich_officer(u: User) -> dict:
    item = u.to_dict()
    active_load = Complaint.query.filter(
        Complaint.assigned_officer_id == u.id,
        Complaint.status.in_(ACTIVE_QUEUE_STATUSES),
    ).count()
    resolved_count = Complaint.query.filter(
        Complaint.assigned_officer_id == u.id,
        Complaint.status == "resolved",
    ).count()
    item["active_workload"] = active_load
    item["resolved_count"] = resolved_count
    return item


@staff_bp.get("")
@role_required("admin")
def list_staff():
    actor = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    query = User.query.filter_by(role="officer")

    if actor.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(actor, req_muni)
        if err:
            return jsonify({"error": err}), 403
        query = query.filter(User.municipality_id == muni_id)
    elif req_muni:
        try:
            query = query.filter(User.municipality_id == int(req_muni))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400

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

    if avail_param := request.args.get("is_available"):
        lowered = avail_param.strip().lower()
        if lowered in ("1", "true", "yes"):
            query = query.filter(User.is_available.is_(True))
        elif lowered in ("0", "false", "no"):
            query = query.filter(User.is_available.is_(False))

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
    return jsonify({"staff": [_enrich_officer(u) for u in officers], "total": len(officers)})


@staff_bp.get("/<int:staff_id>")
@role_required("admin")
def get_staff(staff_id: int):
    actor = get_current_user()
    officer, err = _get_officer_or_none(staff_id, actor=actor)
    if not officer:
        return jsonify({"error": err}), 403 if "Access denied" in (err or "") else 404
    return jsonify({"staff": _enrich_officer(officer)})


@staff_bp.post("")
@role_required("admin")
def create_staff():
    actor = get_current_user()
    raw_body = request.get_json(silent=True) or {}
    ward_id_raw = raw_body.pop("ward_id", None)
    is_available_raw = raw_body.pop("is_available", True)
    req_muni = raw_body.pop("municipality_id", None) or request.headers.get("X-Active-Region-Id")

    payload = create_schema.load(raw_body)
    email = payload["email"].strip().lower()

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    department = db.session.get(Department, payload["department_id"])
    if not department or not department.is_active:
        return jsonify({"error": "Selected department does not exist or is inactive."}), 404

    if actor.role == "admin":
        allowed = get_authorized_municipality_ids(actor) or []
        if department.municipality_id not in allowed:
            return jsonify({"error": "Access denied: cannot add officers to an unauthorized municipality."}), 403
        target_muni_id = department.municipality_id
    else:
        target_muni_id = department.municipality_id or (int(req_muni) if req_muni else None)

    ward = None
    if ward_id_raw not in (None, ""):
        ward = db.session.get(RegionWard, int(ward_id_raw))
        if not ward or (target_muni_id and ward.municipality_id != target_muni_id):
            return jsonify({"error": "Selected ward/zone does not belong to this municipality."}), 400

    temp_password = (payload.get("temporary_password") or "").strip() or generate_temporary_password()
    muni = department.municipality

    officer = User(
        full_name=payload["full_name"].strip(),
        email=email,
        phone=(payload.get("phone") or "").strip() or None,
        role="officer",  # Always hardcoded — staff cannot self-assign admin
        department_id=department.id,
        municipality_id=target_muni_id,
        ward_id=ward.id if ward else None,
        ward_name=ward.name if ward else None,
        country=muni.country if muni else None,
        state=muni.state if muni else None,
        district=muni.district if muni else None,
        city=muni.city if muni else None,
        designation=payload["designation"].strip(),
        region_verified=True,
        is_available=bool(is_available_raw),
        must_change_password=True,
        is_active=True,
    )
    officer.set_password(temp_password)
    db.session.add(officer)
    db.session.flush()
    record_audit_log(
        action="officer_created",
        entity_type="user",
        entity_id=officer.id,
        actor_user_id=actor.id,
        details={"department_id": department.id, "municipality_id": target_muni_id},
    )
    db.session.commit()

    return (
        jsonify(
            {
                "message": "Staff account created successfully.",
                "staff": _enrich_officer(officer),
                "temporary_password": temp_password,
            }
        ),
        201,
    )


@staff_bp.put("/<int:staff_id>")
@staff_bp.patch("/<int:staff_id>")
@role_required("admin")
def update_staff(staff_id: int):
    actor = get_current_user()
    officer, err = _get_officer_or_none(staff_id, actor=actor)
    if not officer:
        return jsonify({"error": err}), 403 if "Access denied" in (err or "") else 404

    raw_body = request.get_json(silent=True) or {}
    ward_id_raw = raw_body.pop("ward_id", "__unset__")
    is_available_raw = raw_body.pop("is_available", "__unset__")

    payload = update_schema.load(raw_body)

    if "department_id" in payload:
        department = db.session.get(Department, payload["department_id"])
        if not department or not department.is_active:
            return jsonify({"error": "Selected department does not exist or is inactive."}), 404
        if actor.role == "admin":
            allowed = get_authorized_municipality_ids(actor) or []
            if department.municipality_id not in allowed:
                return jsonify({"error": "Access denied: cannot reassign officer to another region."}), 403
        officer.department_id = department.id

    if ward_id_raw != "__unset__":
        if ward_id_raw in (None, ""):
            officer.ward_id = None
            officer.ward_name = None
        else:
            ward = db.session.get(RegionWard, int(ward_id_raw))
            if not ward or (officer.municipality_id and ward.municipality_id != officer.municipality_id):
                return jsonify({"error": "Selected ward does not belong to officer's municipality."}), 400
            officer.ward_id = ward.id
            officer.ward_name = ward.name

    if is_available_raw != "__unset__":
        officer.is_available = bool(is_available_raw)

    if "full_name" in payload:
        officer.full_name = payload["full_name"].strip()
    if "phone" in payload:
        officer.phone = (payload["phone"] or "").strip() or None
    if "designation" in payload:
        officer.designation = payload["designation"].strip()
    if "is_active" in payload:
        officer.is_active = bool(payload["is_active"])

    db.session.commit()
    return jsonify({"message": "Staff account updated.", "staff": _enrich_officer(officer)})


@staff_bp.patch("/<int:staff_id>/status")
@role_required("admin")
def toggle_staff_status(staff_id: int):
    actor = get_current_user()
    officer, err = _get_officer_or_none(staff_id, actor=actor)
    if not officer:
        return jsonify({"error": err}), 403 if "Access denied" in (err or "") else 404

    payload = status_schema.load(request.get_json(silent=True) or {})
    officer.is_active = bool(payload["is_active"])
    db.session.commit()

    label = "activated" if officer.is_active else "deactivated"
    return jsonify({"message": f"Staff account {label}.", "staff": _enrich_officer(officer)})


@staff_bp.post("/<int:staff_id>/reset-password")
@role_required("admin")
def reset_staff_password(staff_id: int):
    actor = get_current_user()
    officer, err = _get_officer_or_none(staff_id, actor=actor)
    if not officer:
        return jsonify({"error": err}), 403 if "Access denied" in (err or "") else 404

    temp_password = generate_temporary_password()
    officer.set_password(temp_password)
    officer.must_change_password = True
    officer.failed_login_attempts = 0
    officer.locked_until = None
    db.session.commit()

    return jsonify(
        {
            "message": "Temporary password regenerated.",
            "staff": _enrich_officer(officer),
            "temporary_password": temp_password,
        }
    )
