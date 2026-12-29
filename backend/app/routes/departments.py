"""Department management routes strictly scoped by authorized municipality."""

import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import verify_jwt_in_request

from app.extensions import db
from app.models import Department
from app.schemas.complaint_schema import DepartmentCreateSchema
from app.services.region_service import (
    get_authorized_municipality_ids,
    resolve_admin_active_municipality_id,
)
from app.utils.decorators import get_current_user, role_required

departments_bp = Blueprint("departments", __name__, url_prefix="/api/departments")
department_schema = DepartmentCreateSchema()


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@departments_bp.get("")
def list_departments():
    include_stats = request.args.get("include_stats", "0") in ("1", "true", "yes")
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")

    query = Department.query
    # Check if caller is authenticated for strict regional scoping
    user = None
    try:
        verify_jwt_in_request(optional=True)
        user = get_current_user()
    except Exception:
        user = None

    if user and user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
        query = query.filter(Department.municipality_id == muni_id)
    elif user and user.role == "officer" and user.municipality_id:
        query = query.filter(Department.municipality_id == user.municipality_id)
    elif user and user.role == "citizen" and user.municipality_id and not req_muni:
        query = query.filter(Department.municipality_id == user.municipality_id)
    elif req_muni not in (None, ""):
        try:
            query = query.filter(Department.municipality_id == int(req_muni))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400

    departments = query.order_by(Department.name.asc()).all()
    return jsonify(
        {"departments": [d.to_dict(include_stats=include_stats) for d in departments]}
    )


@departments_bp.post("")
@role_required("admin")
def create_department():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    req_muni = body.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    clean_body = {k: v for k, v in body.items() if k != "municipality_id"}
    payload = department_schema.load(clean_body)

    muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
    if err:
        return jsonify({"error": err}), 403
    if not muni_id:
        return jsonify({"error": "Please select a municipality before creating a department."}), 400

    name = payload["name"].strip()
    slug = (payload.get("slug") or _slugify(name)).strip()

    if Department.query.filter(
        Department.municipality_id == muni_id,
        (Department.name == name) | (Department.slug == slug),
    ).first():
        return jsonify({"error": "Department with this name or slug already exists in this municipality."}), 409

    dept = Department(
        municipality_id=muni_id,
        name=name,
        slug=slug,
        description=payload.get("description"),
        contact_email=payload.get("contact_email"),
        contact_phone=payload.get("contact_phone"),
        is_active=payload.get("is_active", True),
    )
    db.session.add(dept)
    db.session.commit()
    return jsonify({"message": "Department created.", "department": dept.to_dict()}), 201


@departments_bp.put("/<int:department_id>")
@role_required("admin")
def update_department(department_id: int):
    user = get_current_user()
    dept = db.session.get(Department, department_id)
    if not dept:
        return jsonify({"error": "Department not found."}), 404

    if user.role == "admin":
        allowed = get_authorized_municipality_ids(user) or []
        if dept.municipality_id not in allowed:
            return jsonify({"error": "Access denied: department belongs to an unauthorized region."}), 403

    body = request.get_json(silent=True) or {}
    clean_body = {k: v for k, v in body.items() if k != "municipality_id"}
    payload = department_schema.load(clean_body, partial=True)
    if "name" in payload:
        dept.name = payload["name"].strip()
    if "description" in payload:
        dept.description = payload["description"]
    if "contact_email" in payload:
        dept.contact_email = payload["contact_email"]
    if "contact_phone" in payload:
        dept.contact_phone = payload["contact_phone"]
    if "is_active" in payload:
        dept.is_active = bool(payload["is_active"])

    db.session.commit()
    return jsonify({"message": "Department updated.", "department": dept.to_dict()})
