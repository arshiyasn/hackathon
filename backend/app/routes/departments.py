"""Department management routes."""

import re

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import Department
from app.schemas.complaint_schema import DepartmentCreateSchema
from app.utils.decorators import role_required

departments_bp = Blueprint("departments", __name__, url_prefix="/api/departments")
department_schema = DepartmentCreateSchema()


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@departments_bp.get("")
def list_departments():
    include_stats = request.args.get("include_stats", "0") in ("1", "true", "yes")
    departments = Department.query.order_by(Department.name.asc()).all()
    return jsonify(
        {"departments": [d.to_dict(include_stats=include_stats) for d in departments]}
    )


@departments_bp.post("")
@role_required("admin")
def create_department():
    payload = department_schema.load(request.get_json(silent=True) or {})
    name = payload["name"].strip()
    slug = (payload.get("slug") or _slugify(name)).strip()

    if Department.query.filter((Department.name == name) | (Department.slug == slug)).first():
        return jsonify({"error": "Department with this name or slug already exists."}), 409

    dept = Department(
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
    dept = db.session.get(Department, department_id)
    if not dept:
        return jsonify({"error": "Department not found."}), 404

    payload = department_schema.load(request.get_json(silent=True) or {}, partial=True)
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
