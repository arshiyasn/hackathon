"""Administrator platform routes: citizens, categories, storage, settings, hotspots, duplicates, queue, SLA, reports."""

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
    Municipality,
    PlatformSetting,
    User,
)
from app.schemas.complaint_schema import CategorySchema, CitizenStatusSchema
from app.services.ai_recommender import get_location_hotspot_analytics
from app.services.audit_service import record_audit_log
from app.services.queue_service import auto_route_and_assign_complaint, get_prioritized_queue
from app.services.region_service import (
    get_authorized_municipality_ids,
    get_authorized_ward_ids_for_municipality,
    resolve_admin_active_municipality_id,
)
from app.services.sla_service import (
    check_and_escalate_overdue_complaints,
    get_sla_monitoring_summary,
    manual_escalate_to_super_admin,
    record_delay_reason,
    send_sla_reminder,
)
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
    actor = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    query = User.query.filter_by(role="citizen")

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
    actor = get_current_user()
    citizen = db.session.get(User, citizen_id)
    if not citizen or citizen.role != "citizen":
        return jsonify({"error": "Citizen account not found."}), 404
    if actor.role == "admin":
        allowed = get_authorized_municipality_ids(actor) or []
        if citizen.municipality_id not in allowed:
            return jsonify({"error": "Access denied: citizen belongs to another region."}), 403
    payload = citizen_status_schema.load(request.get_json(silent=True) or {})
    citizen.is_active = bool(payload["is_active"])
    record_audit_log(
        action="citizen_status_update",
        entity_type="user",
        entity_id=citizen.id,
        actor_user_id=actor.id,
        details={"is_active": citizen.is_active},
    )
    db.session.commit()
    label = "activated" if citizen.is_active else "deactivated"
    return jsonify({"message": f"Citizen account {label}.", "citizen": citizen.to_dict()})


@admin_platform_bp.get("/queue")
@role_required("admin", "officer")
def get_complaint_queue():
    """Return backend-ordered intelligent complaint queue scoped strictly to authorized region."""
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    unassigned_only = request.args.get("unassigned_only", "0") in ("1", "true", "yes")
    limit = min(200, max(1, request.args.get("limit", 100, type=int)))

    if user.role == "officer":
        muni_id = user.municipality_id
        ward_ids = [user.ward_id] if user.ward_id else None
    else:
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
        ward_ids = get_authorized_ward_ids_for_municipality(user, muni_id) if muni_id else None

    queue = get_prioritized_queue(
        municipality_id=muni_id,
        ward_ids=ward_ids,
        include_assigned=not unassigned_only,
        limit=limit,
    )
    if user.role == "officer" and user.department_id:
        queue = [
            item
            for item in queue
            if item["department_id"] == user.department_id or item["assigned_officer_id"] == user.id
        ]
    return jsonify({"queue": queue, "total": len(queue)})


@admin_platform_bp.post("/queue/auto-assign/<identifier>")
@role_required("admin")
def trigger_auto_assign(identifier: str):
    """Automatically route a complaint to the right municipal department and available officer."""
    from app.services.complaint_service import get_complaint_by_identifier
    from app.services.region_service import can_user_access_complaint

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(actor, complaint)
    if not ok:
        return jsonify({"error": msg}), 403

    result = auto_route_and_assign_complaint(complaint, actor_user_id=actor.id)
    if not result["assigned"]:
        return jsonify({"error": result["reason"], "result": result}), 409
    return jsonify({"message": result["note"], "result": result, "complaint": complaint.to_dict(include_details=True)})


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
@role_required("super_admin")
def storage_cleanup():
    return jsonify(cleanup_orphaned_files())


@admin_platform_bp.get("/settings")
@role_required("admin")
def list_settings():
    rows = PlatformSetting.query.order_by(PlatformSetting.key.asc()).all()
    return jsonify({"settings": [s.to_dict() for s in rows]})


@admin_platform_bp.put("/settings")
@role_required("super_admin")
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
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    days = min(365, max(7, request.args.get("days", 90, type=int)))
    muni_id = user.municipality_id if user.role == "officer" else None
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
    return jsonify(get_location_hotspot_analytics(days=days, municipality_id=muni_id))


@admin_platform_bp.get("/duplicates")
@role_required("admin")
def duplicate_review_queue():
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id = None
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
    elif req_muni:
        muni_id = int(req_muni)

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
        if muni_id is not None and v.complaint.municipality_id != muni_id:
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


@admin_platform_bp.get("/sla/overview")
@role_required("admin")
def admin_sla_overview():
    """Regional SLA monitoring overview strictly scoped to the admin's authorized municipality."""
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id = None
    ward_ids = None
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
        ward_ids = get_authorized_ward_ids_for_municipality(user, muni_id) if muni_id else None
    elif req_muni:
        try:
            muni_id = int(req_muni)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400
    return jsonify(get_sla_monitoring_summary(municipality_id=muni_id, ward_ids=ward_ids))


@admin_platform_bp.post("/complaints/<identifier>/remind")
@role_required("admin")
def admin_send_complaint_reminder(identifier: str):
    from app.services.complaint_service import get_complaint_by_identifier
    from app.services.region_service import can_user_access_complaint

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(actor, complaint)
    if not ok:
        return jsonify({"error": msg}), 403
    note = (request.get_json(silent=True) or {}).get("note")
    res = send_sla_reminder(complaint, actor=actor, note=note)
    return jsonify({"message": "SLA reminder sent.", "reminder": res})


@admin_platform_bp.patch("/complaints/<identifier>/delay-reason")
@role_required("admin", "officer")
def update_complaint_delay_reason(identifier: str):
    from app.services.complaint_service import get_complaint_by_identifier
    from app.services.region_service import can_user_access_complaint

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(actor, complaint)
    if not ok:
        return jsonify({"error": msg}), 403
    reason = ((request.get_json(silent=True) or {}).get("reason") or "").strip()
    if len(reason) < 5:
        return jsonify({"error": "Please enter a clear delay reason (min 5 characters)."}), 400
    updated = record_delay_reason(complaint, actor=actor, reason=reason)
    return jsonify({"message": "Delay reason recorded.", "complaint": updated.to_dict(include_details=True)})


@admin_platform_bp.post("/complaints/<identifier>/escalate")
@role_required("admin")
def admin_manual_escalate(identifier: str):
    from app.services.complaint_service import get_complaint_by_identifier
    from app.services.region_service import can_user_access_complaint

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(actor, complaint)
    if not ok:
        return jsonify({"error": msg}), 403
    if complaint.status in ("resolved", "rejected", "withdrawn"):
        return jsonify({"error": f"Cannot escalate a {complaint.status} complaint."}), 400
    reason = ((request.get_json(silent=True) or {}).get("reason") or "").strip()
    if len(reason) < 5:
        return jsonify({"error": "Please provide an escalation reason (min 5 characters)."}), 400
    esc = manual_escalate_to_super_admin(complaint, actor=actor, reason=reason)
    return jsonify({"message": "Complaint escalated to Super Administrator.", "escalation": esc.to_dict()})


@admin_platform_bp.post("/sla/check-escalations")
@role_required("admin")
def trigger_sla_escalations():
    user = get_current_user()
    req_muni = (request.get_json(silent=True) or {}).get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id = None
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
    return jsonify(check_and_escalate_overdue_complaints(actor_user_id=user.id, municipality_id=muni_id))


@admin_platform_bp.get("/escalations")
@role_required("admin", "officer")
def list_escalations():
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id = user.municipality_id if user.role == "officer" else None
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403

    esc_rows = (
        ComplaintEscalation.query.order_by(ComplaintEscalation.created_at.desc())
        .limit(150)
        .all()
    )
    overdue_query = Complaint.query.filter(
        Complaint.status.notin_(("resolved", "rejected", "withdrawn")),
        Complaint.sla_deadline_at.isnot(None),
    )
    if muni_id is not None:
        overdue_query = overdue_query.filter(Complaint.municipality_id == muni_id)
    if user.role == "officer" and user.department_id:
        overdue_query = overdue_query.filter(
            (Complaint.department_id == user.department_id)
            | (Complaint.assigned_officer_id == user.id)
        )
    overdue = [c.to_dict() for c in overdue_query.all() if c.is_overdue]
    filtered_esc = [
        e.to_dict()
        for e in esc_rows
        if e.complaint
        and (muni_id is None or e.complaint.municipality_id == muni_id)
        and (
            user.role in ("admin", "super_admin")
            or not user.department_id
            or e.complaint.department_id == user.department_id
        )
    ]
    return jsonify(
        {
            "overdue_complaints": overdue,
            "overdue_count": len(overdue),
            "escalations": filtered_esc,
        }
    )


@admin_platform_bp.get("/audit-logs")
@role_required("admin")
def list_audit_logs():
    rows = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(150).all()
    return jsonify({"logs": [r.to_dict() for r in rows], "total": len(rows)})


@admin_platform_bp.get("/officers/performance")
@role_required("admin")
def officer_performance():
    actor = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    oq = User.query.filter_by(role="officer")
    if actor.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(actor, req_muni)
        if err:
            return jsonify({"error": err}), 403
        oq = oq.filter(User.municipality_id == muni_id)
    elif req_muni:
        oq = oq.filter(User.municipality_id == int(req_muni))

    officers = oq.order_by(User.full_name.asc()).all()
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
                "ward_name": o.ward_name or "All Wards",
                "is_active": bool(o.is_active),
                "is_available": bool(o.is_available),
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
    from app.services.analytics_service import get_admin_dashboard

    actor = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id = None
    if actor.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(actor, req_muni)
        if err:
            return jsonify({"error": err}), 403
    elif req_muni:
        muni_id = int(req_muni)

    muni = db.session.get(Municipality, muni_id) if muni_id else None
    dash = get_admin_dashboard(municipality_id=muni_id, user=actor)
    cq = Complaint.query.filter_by(municipality_id=muni_id) if muni_id else Complaint.query
    overdue_count = sum(1 for c in cq.all() if c.is_overdue)
    escalated_count = cq.filter_by(is_escalated=True).count()
    return jsonify(
        {
            "municipality": muni.name if muni else "All Municipalities (Platform-Wide)",
            "municipality_code": muni.code if muni else "ALL",
            "kpis": dash["kpis"],
            "overdue_complaints": overdue_count,
            "escalated_complaints": escalated_count,
            "departments": dash["departments"],
            "categories": dash["categories"],
            "priorities": dash["priorities"],
            "ai_metrics": dash["ai_metrics"],
        }
    )
