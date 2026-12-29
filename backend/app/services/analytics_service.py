"""Database-driven multi-region analytics and GeoJSON map services."""

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import func

from app.extensions import db
from app.models import (
    AIVerification,
    Complaint,
    Department,
    Feedback,
    Municipality,
    User,
)
from app.services.region_service import get_authorized_ward_ids_for_municipality


def _avg_resolution_hours(resolved_complaints: list[Complaint]) -> float:
    durations = []
    for c in resolved_complaints:
        if c.resolved_at and c.created_at:
            diff = (c.resolved_at - c.created_at).total_seconds() / 3600.0
            if diff >= 0:
                durations.append(diff)
    if not durations:
        return 0.0
    return round(sum(durations) / len(durations), 1)


def get_public_stats() -> dict:
    total = Complaint.query.count()
    resolved_rows = Complaint.query.filter_by(status="resolved").all()
    resolved = len(resolved_rows)
    in_progress = Complaint.query.filter(
        Complaint.status.in_(("assigned", "in_progress", "ai_verified"))
    ).count()
    active_departments = Department.query.filter_by(is_active=True).count()
    active_municipalities = Municipality.query.filter_by(is_active=True).count()
    citizens = User.query.filter_by(role="citizen").count()
    resolution_rate = round((resolved / total) * 100, 1) if total else 0.0

    return {
        "total_complaints": total,
        "resolved_complaints": resolved,
        "in_progress_complaints": in_progress,
        "resolution_rate": resolution_rate,
        "avg_resolution_hours": _avg_resolution_hours(resolved_rows),
        "active_departments": active_departments,
        "active_municipalities": active_municipalities,
        "registered_citizens": citizens,
    }


def get_citizen_dashboard(user_id: int) -> dict:
    base = Complaint.query.filter_by(citizen_id=user_id)
    total = base.count()
    in_progress = base.filter(
        Complaint.status.in_(("ai_verified", "assigned", "in_progress"))
    ).count()
    resolved = base.filter_by(status="resolved").count()
    pending_review = base.filter(
        Complaint.status.in_(("submitted", "pending_review"))
    ).count()
    rejected = base.filter_by(status="rejected").count()
    withdrawn = base.filter_by(status="withdrawn").count()
    recent = base.order_by(Complaint.created_at.desc()).limit(5).all()

    return {
        "stats": {
            "total": total,
            "in_progress": in_progress,
            "resolved": resolved,
            "pending_review": pending_review,
            "rejected": rejected,
            "withdrawn": withdrawn,
        },
        "recent_complaints": [c.to_dict() for c in recent],
    }


def get_admin_dashboard(municipality_id: int | None = None, user: User | None = None) -> dict:
    cq = Complaint.query
    dq = Department.query
    oq = User.query.filter_by(role="officer", is_active=True)
    fq = Feedback.query

    if municipality_id is not None:
        cq = cq.filter(Complaint.municipality_id == municipality_id)
        dq = dq.filter(Department.municipality_id == municipality_id)
        oq = oq.filter(User.municipality_id == municipality_id)
        fq = fq.filter(Feedback.municipality_id == municipality_id)

    if user and user.role == "admin" and municipality_id is not None:
        allowed_wards = get_authorized_ward_ids_for_municipality(user, municipality_id)
        if allowed_wards is not None:
            cq = cq.filter(Complaint.ward_id.in_(allowed_wards))

    all_complaints = cq.order_by(Complaint.created_at.asc()).all()
    complaint_ids = [c.id for c in all_complaints]
    total = len(all_complaints)
    new_count = sum(1 for c in all_complaints if c.status == "submitted")
    assigned_count = sum(1 for c in all_complaints if c.status == "assigned")
    resolved_rows = [c for c in all_complaints if c.status == "resolved"]
    resolved = len(resolved_rows)
    withdrawn = sum(1 for c in all_complaints if c.status == "withdrawn")
    rejected = sum(1 for c in all_complaints if c.status == "rejected")
    pending = sum(
        1
        for c in all_complaints
        if c.status in ("submitted", "pending_review", "ai_verified", "assigned", "in_progress")
    )
    in_progress = sum(1 for c in all_complaints if c.status == "in_progress")
    overdue = sum(1 for c in all_complaints if c.is_overdue)
    escalated = sum(1 for c in all_complaints if c.is_escalated)
    pending_assignments = sum(
        1
        for c in all_complaints
        if c.department_id is None
        and c.status not in ("resolved", "rejected", "withdrawn")
    )
    urgent = sum(1 for c in all_complaints if c.priority in ("critical", "urgent"))
    high_count = sum(1 for c in all_complaints if c.priority == "high")
    normal_count = sum(1 for c in all_complaints if c.priority in ("normal", "medium", "low"))
    available_officers = oq.filter(User.is_available.is_(True)).count()
    resolution_rate = round((resolved / total) * 100, 1) if total else 0.0

    # Monthly trend over the last 6 months (ending current UTC month)
    now = datetime.now(timezone.utc)
    month_keys: list[str] = []
    month_labels: list[str] = []
    for offset in range(5, -1, -1):
        month = now.month - offset
        year = now.year
        while month <= 0:
            month += 12
            year -= 1
        key = f"{year:04d}-{month:02d}"
        month_keys.append(key)
        month_labels.append(datetime(year, month, 1).strftime("%b %Y"))

    filed_by_month: dict[str, int] = defaultdict(int)
    resolved_by_month: dict[str, int] = defaultdict(int)
    category_counts: dict[str, int] = defaultdict(int)
    priority_counts: dict[str, int] = defaultdict(int)
    status_counts: dict[str, int] = defaultdict(int)

    for c in all_complaints:
        if c.created_at:
            filed_by_month[c.created_at.strftime("%Y-%m")] += 1
        if c.resolved_at:
            resolved_by_month[c.resolved_at.strftime("%Y-%m")] += 1
        category_counts[c.category] += 1
        priority_counts[c.priority] += 1
        status_counts[c.status] += 1

    departments = dq.order_by(Department.name.asc()).all()
    department_stats = [
        {
            "id": d.id,
            "name": d.name,
            "total": d.complaints.count(),
            "resolved": d.complaints.filter_by(status="resolved").count(),
            "withdrawn": d.complaints.filter_by(status="withdrawn").count(),
            "active": d.complaints.filter(
                Complaint.status.notin_(("resolved", "rejected", "withdrawn"))
            ).count(),
        }
        for d in departments
    ]

    if complaint_ids:
        vq = AIVerification.query.filter(AIVerification.complaint_id.in_(complaint_ids))
        total_verifications = vq.count()
        verified_runs = vq.filter_by(is_verified=True).count()
        duplicate_runs = vq.filter_by(is_duplicate=True).count()
        avg_conf = (
            db.session.query(func.avg(AIVerification.confidence_score))
            .filter(AIVerification.complaint_id.in_(complaint_ids))
            .scalar()
            or 0.0
        )
    else:
        total_verifications = verified_runs = duplicate_runs = 0
        avg_conf = 0.0

    feedback_count = fq.count()
    avg_rating = (
        db.session.query(func.avg(Feedback.rating))
        .filter(Feedback.id.in_([f.id for f in fq.all()]))
        .scalar()
        if feedback_count
        else 0.0
    )

    top_categories = sorted(
        [{"category": k, "count": v} for k, v in category_counts.items()],
        key=lambda item: item["count"],
        reverse=True,
    )

    recent_complaints = sorted(
        all_complaints,
        key=lambda c: c.created_at or datetime.min,
        reverse=True,
    )[:6]

    muni = db.session.get(Municipality, municipality_id) if municipality_id else None

    return {
        "municipality": muni.to_dict() if muni else None,
        "kpis": {
            "total_complaints": total,
            "new_complaints": new_count,
            "pending_complaints": pending,
            "assigned_complaints": assigned_count,
            "in_progress_complaints": in_progress,
            "resolved_complaints": resolved,
            "withdrawn_complaints": withdrawn,
            "rejected_complaints": rejected,
            "overdue_complaints": overdue,
            "escalated_complaints": escalated,
            "pending_assignments": pending_assignments,
            "critical_complaints": urgent,
            "urgent_complaints": urgent,
            "high_priority_complaints": high_count,
            "normal_priority_complaints": normal_count,
            "available_officers": available_officers,
            "resolution_rate": resolution_rate,
            "avg_resolution_hours": _avg_resolution_hours(resolved_rows),
            "avg_citizen_rating": round(float(avg_rating or 0.0), 2) if feedback_count else 0.0,
            "feedback_count": feedback_count,
        },
        "trends": {
            "labels": month_labels,
            "filed": [filed_by_month[k] for k in month_keys],
            "resolved": [resolved_by_month[k] for k in month_keys],
        },
        "categories": top_categories,
        "priorities": dict(priority_counts),
        "statuses": dict(status_counts),
        "departments": department_stats,
        "ai_metrics": {
            "total_runs": total_verifications,
            "verified_runs": verified_runs,
            "duplicate_flags": duplicate_runs,
            "avg_confidence_percent": round(float(avg_conf) * 100, 1),
        },
        "recent_complaints": [c.to_dict() for c in recent_complaints],
    }


def build_geojson_collection(complaints: list[Complaint], municipality: Municipality | None = None) -> dict:
    """Return an RFC 7946 GeoJSON FeatureCollection centered dynamically on authorized region."""
    if municipality:
        center = [float(municipality.center_lng), float(municipality.center_lat)]
    elif complaints:
        avg_lat = sum(float(c.latitude) for c in complaints) / len(complaints)
        avg_lng = sum(float(c.longitude) for c in complaints) / len(complaints)
        center = [round(avg_lng, 6), round(avg_lat, 6)]
    else:
        center = [78.3422, 12.7488]

    return {
        "type": "FeatureCollection",
        "metadata": {
            "count": len(complaints),
            "center": center,
            "municipality_id": municipality.id if municipality else None,
            "municipality_name": municipality.name if municipality else None,
            "radius_km": float(municipality.radius_km) if municipality else None,
        },
        "features": [c.to_geojson_feature(include_staff_details=True) for c in complaints],
    }
