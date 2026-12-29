"""Administrator platform routes: citizens, categories, storage, settings, hotspots, duplicates."""

import re

from flask import Blueprint, jsonify, request
from sqlalchemy import or_

from app.extensions import db
from app.models import (
    AIVerification,
    AuditLog,
    Category,
    Complaint,
    ComplaintEscalation,
    Department,
    PlatformSetting,
    User,
)
from app.schemas.complaint_schema import CategorySchema, CitizenStatusSchema
from app.services.ai_recommender import get_location_hotspot_analytics
from app.services.audit_service import record_audit_log
from app.services.sla_service import check_and_escalate_overdue_complaints
from app.services.storage_service import cleanup_orphaned_files, get_storage_statistics
from app.utils.decorators import get_current_user, role_required

admin_platform_bp = Blueprint("admin_platform", __name__, url_prefix="/api/admin")

category_schema = CategorySchema()
citizen_status_schema = CitizenStatusSchema()

ALLOWED_SETTING_KEYS = {
    "max_upload_mb",
    "max_images_per_complaint",
    "storage_quota_mb",
    "ai_confidence_threshold",
    "duplicate_radius_meters",
    "duplicate_hash_distance",
}


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@admin_platform_bp.get("/citizens")
@role_required("admin")
def list_citizens():
    query = User.query.filter_by(role="citizen")
    if search := (request.args.get("search") or "").strip():
        p = f"%{search}%"
        query = query.filter(
            or_(User.full_name.ilike(p), User.email.ilike(p), User.phone.ilike(p))
        )
    citizens = query.order_by(User.created_at.desc()).all()
    results = []
    for c in citizens:
        item = c.to_dict()
        item["total_complaints"] = Complaint.query.filter_by(citizen_id=c.id).count()
        item["resolved_complaints"] = Complaint.query.filter_by(
            citizen_id=c.id, status="resolved"
        ).count()
        item["withdrawn_complaints"] = Complaint.query.filter_by(
            citizen_id=c.id, status="withdrawn"
        ).count()
        results.append(item)
    return jsonify({"citizens": results, "total": len(results)})


@admin_platform_bp.patch("/citizens/<int:citizen_id>/status")
@role_required("admin")
def update_citizen_status(citizen_id: int):
    citizen = db.session.get(User, citizen_id)
    if not citizen or citizen.role != "citizen":
        return jsonify({"error": "Citizen account not found."}), 404
    payload = citizen_status_schema.load(request.get_json(silent=True) or {})
    citizen.is_active = bool(payload["is_active"])
    record_audit_log(
        action="citizen_status_update",
        entity_type="user",
        entity_id=citizen.id,
        actor_user_id=get_current_user().id,
        details={"is_active": citizen.is_active},
    )
    db.session.commit()
    label = "activated" if citizen.is_active else "deactivated"
    return jsonify({"message": f"Citizen account {label}.", "citizen": citizen.to_dict()})


@admin_platform_bp.get("/categories")
@role_required("admin")
def list_all_categories():
    rows = Category.query.order_by(Category.name.asc()).all()
    return jsonify({"categories": [c.to_dict() for c in rows]})


@admin_platform_bp.post("/categories")
@role_required("admin")
def create_category():
    payload = category_schema.load(request.get_json(silent=True) or {})
    name = payload["name"].strip()
    slug = (payload.get("slug") or _slugify(name)).strip()
    if Category.query.filter((Category.name == name) | (Category.slug == slug)).first():
        return jsonify({"error": "Category with this name or slug already exists."}), 409
    if payload.get("default_department_id"):
        if not db.session.get(Department, payload["default_department_id"]):
            return jsonify({"error": "Default department not found."}), 404
    cat = Category(
        name=name,
        slug=slug,
        description=payload.get("description"),
        upload_guidelines=payload.get("upload_guidelines"),
        sla_hours=int(payload.get("sla_hours") or 48),
        default_department_id=payload.get("default_department_id"),
        is_active=payload.get("is_active", True),
    )
    db.session.add(cat)
    record_audit_log(
        action="category_created",
        entity_type="category",
        entity_id=slug,
        actor_user_id=get_current_user().id,
        details={"name": name, "sla_hours": cat.sla_hours},
    )
    db.session.commit()
    return jsonify({"message": "Category created.", "category": cat.to_dict()}), 201


@admin_platform_bp.put("/categories/<int:category_id>")
@role_required("admin")
def update_category(category_id: int):
    cat = db.session.get(Category, category_id)
    if not cat:
        return jsonify({"error": "Category not found."}), 404
    payload = category_schema.load(request.get_json(silent=True) or {}, partial=True)
    if "name" in payload:
        cat.name = payload["name"].strip()
    if "description" in payload:
        cat.description = payload["description"]
    if "upload_guidelines" in payload:
        cat.upload_guidelines = payload["upload_guidelines"]
    if "sla_hours" in payload:
        cat.sla_hours = int(payload["sla_hours"])
    if "default_department_id" in payload:
        cat.default_department_id = payload["default_department_id"]
    if "is_active" in payload:
        cat.is_active = bool(payload["is_active"])
    record_audit_log(
        action="category_updated",
        entity_type="category",
        entity_id=cat.id,
        actor_user_id=get_current_user().id,
        details={"name": cat.name, "sla_hours": cat.sla_hours, "is_active": cat.is_active},
    )
    db.session.commit()
    return jsonify({"message": "Category updated.", "category": cat.to_dict()})


@admin_platform_bp.get("/storage")
@role_required("admin")
def storage_stats():
    return jsonify(get_storage_statistics())


@admin_platform_bp.post("/storage/cleanup")
@role_required("admin")
def storage_cleanup():
    return jsonify(cleanup_orphaned_files())


@admin_platform_bp.get("/settings")
@role_required("admin")
def list_settings():
    rows = PlatformSetting.query.order_by(PlatformSetting.key.asc()).all()
    return jsonify({"settings": [s.to_dict() for s in rows]})


@admin_platform_bp.put("/settings")
@role_required("admin")
def update_settings():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    updates = body.get("settings")
    if not isinstance(updates, dict):
        return jsonify({"error": "Expected JSON object with a 'settings' map."}), 400

    updated_rows = []
    for key, raw_val in updates.items():
        if key not in ALLOWED_SETTING_KEYS:
            return jsonify({"error": f"Unsupported setting key: {key}"}), 400
        try:
            num = float(raw_val)
            if num <= 0:
                raise ValueError()
        except (TypeError, ValueError):
            return jsonify({"error": f"Setting '{key}' must be a positive number."}), 400
        row = PlatformSetting.query.filter_by(key=key).first()
        if row:
            row.value = str(raw_val)
            row.updated_by_user_id = user.id
        else:
            row = PlatformSetting(key=key, value=str(raw_val), updated_by_user_id=user.id)
            db.session.add(row)
        updated_rows.append(row)

    db.session.commit()
    return jsonify(
        {
            "message": "Platform settings updated.",
            "settings": [r.to_dict() for r in updated_rows],
        }
    )


@admin_platform_bp.get("/analytics/hotspots")
@role_required("admin", "officer")
def location_hotspots():
    days = min(365, max(7, request.args.get("days", 90, type=int)))
    return jsonify(get_location_hotspot_analytics(days=days))


@admin_platform_bp.get("/duplicates")
@role_required("admin")
def duplicate_review_queue():
    dups = (
        AIVerification.query.filter_by(is_duplicate=True)
        .order_by(AIVerification.verified_at.desc())
        .all()
    )
    items = []
    seen_complaint_ids = set()
    for v in dups:
        if v.complaint_id in seen_complaint_ids or not v.complaint:
            continue
        seen_complaint_ids.add(v.complaint_id)
        items.append(
            {
                "complaint": v.complaint.to_dict(),
                "verification": v.to_dict(),
                "matched_complaint": (
                    v.duplicate_of.to_dict() if v.duplicate_of else None
                ),
            }
        )
    return jsonify({"duplicates": items, "total": len(items)})


@admin_platform_bp.post("/sla/check-escalations")
@role_required("admin")
def trigger_sla_escalations():
    """Run overdue SLA scan, escalate unresolved complaints, and notify officers & admins."""
    user = get_current_user()
    return jsonify(check_and_escalate_overdue_complaints(actor_user_id=user.id))


@admin_platform_bp.get("/escalations")
@role_required("admin", "officer")
def list_escalations():
    """List escalation history and currently overdue complaints."""
    user = get_current_user()
    esc_rows = (
        ComplaintEscalation.query.order_by(ComplaintEscalation.created_at.desc())
        .limit(100)
        .all()
    )
    overdue_query = Complaint.query.filter(
        Complaint.status.notin_(("resolved", "rejected", "withdrawn")),
        Complaint.sla_deadline_at.isnot(None),
    )
    if user.role == "officer" and user.department_id:
        overdue_query = overdue_query.filter(Complaint.department_id == user.department_id)
    overdue = [c.to_dict() for c in overdue_query.all() if c.is_overdue]
    return jsonify(
        {
            "overdue_complaints": overdue,
            "overdue_count": len(overdue),
            "escalations": [
                e.to_dict()
                for e in esc_rows
                if user.role == "admin"
                or not user.department_id
                or (e.complaint and e.complaint.department_id == user.department_id)
            ],
        }
    )


@admin_platform_bp.get("/audit-logs")
@role_required("admin")
def list_audit_logs():
    """Return latest immutable audit log entries for administrator oversight."""
    rows = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(150).all()
    return jsonify({"logs": [r.to_dict() for r in rows], "total": len(rows)})


@admin_platform_bp.get("/officers/performance")
@role_required("admin")
def officer_performance():
    """Database-aggregated officer workload, SLA overdue, and resolution metrics."""
    officers = User.query.filter_by(role="officer").order_by(User.full_name.asc()).all()
    stats = []
    for o in officers:
        assigned = Complaint.query.filter_by(assigned_officer_id=o.id).all()
        resolved = [c for c in assigned if c.status == "resolved"]
        overdue = [c for c in assigned if c.is_overdue]
        active = [
            c for c in assigned if c.status not in ("resolved", "rejected", "withdrawn")
        ]
        durations = [
            (c.resolved_at - c.created_at).total_seconds() / 3600.0
            for c in resolved
            if c.resolved_at and c.created_at and c.resolved_at >= c.created_at
        ]
        stats.append(
            {
                "officer_id": o.id,
                "full_name": o.full_name,
                "designation": o.designation or "Officer",
                "department_name": o.department.name if o.department else "All Departments",
                "is_active": bool(o.is_active),
                "total_assigned": len(assigned),
                "active": len(active),
                "resolved": len(resolved),
                "overdue": len(overdue),
                "avg_resolution_hours": round(sum(durations) / len(durations), 1) if durations else 0.0,
            }
        )
    return jsonify({"officers": stats})


@admin_platform_bp.get("/reports/summary")
@role_required("admin")
def export_summary_report():
    """Return structured municipal SLA, department, and escalation summary report."""
    from app.services.analytics_service import get_admin_dashboard

    dash = get_admin_dashboard()
    overdue_count = sum(1 for c in Complaint.query.all() if c.is_overdue)
    escalated_count = Complaint.query.filter_by(is_escalated=True).count()
    return jsonify(
        {
            "municipality": "Kuppam Municipality",
            "kpis": dash["kpis"],
            "overdue_complaints": overdue_count,
            "escalated_complaints": escalated_count,
            "departments": dash["departments"],
            "categories": dash["categories"],
            "priorities": dash["priorities"],
            "ai_metrics": dash["ai_metrics"],
        }
    )
