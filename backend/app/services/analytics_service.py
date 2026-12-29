"""Database-driven analytics and GeoJSON map services."""

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import func

from app.extensions import db
from app.models import AIVerification, Complaint, Department, Feedback, User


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
    citizens = User.query.filter_by(role="citizen").count()
    resolution_rate = round((resolved / total) * 100, 1) if total else 0.0

    return {
        "total_complaints": total,
        "resolved_complaints": resolved,
        "in_progress_complaints": in_progress,
        "resolution_rate": resolution_rate,
        "avg_resolution_hours": _avg_resolution_hours(resolved_rows),
        "active_departments": active_departments,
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


def get_admin_dashboard() -> dict:
    all_complaints = Complaint.query.order_by(Complaint.created_at.asc()).all()
    total = len(all_complaints)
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
    critical = sum(1 for c in all_complaints if c.priority in ("critical", "urgent"))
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

    # Department workload breakdown
    departments = Department.query.order_by(Department.name.asc()).all()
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

    total_verifications = AIVerification.query.count()
    verified_runs = AIVerification.query.filter_by(is_verified=True).count()
    duplicate_runs = AIVerification.query.filter_by(is_duplicate=True).count()
    avg_conf = db.session.query(func.avg(AIVerification.confidence_score)).scalar() or 0.0
    avg_rating = db.session.query(func.avg(Feedback.rating)).scalar() or 0.0
    feedback_count = Feedback.query.count()

    top_categories = sorted(
        [{"category": k, "count": v} for k, v in category_counts.items()],
        key=lambda item: item["count"],
        reverse=True,
    )

    recent_complaints = (
        Complaint.query.order_by(Complaint.created_at.desc()).limit(6).all()
    )

    return {
        "kpis": {
            "total_complaints": total,
            "pending_complaints": pending,
            "in_progress_complaints": in_progress,
            "resolved_complaints": resolved,
            "withdrawn_complaints": withdrawn,
            "rejected_complaints": rejected,
            "overdue_complaints": overdue,
            "escalated_complaints": escalated,
            "pending_assignments": pending_assignments,
            "critical_complaints": critical,
            "resolution_rate": resolution_rate,
            "avg_resolution_hours": _avg_resolution_hours(resolved_rows),
            "avg_citizen_rating": round(float(avg_rating), 2) if feedback_count else 0.0,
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


def build_geojson_collection(complaints: list[Complaint]) -> dict:
    """Return an RFC 7946 GeoJSON FeatureCollection for authorized Leaflet maps."""
    return {
        "type": "FeatureCollection",
        "metadata": {
            "count": len(complaints),
            "center": [78.3422, 12.7488],  # [lng, lat] Kuppam
        },
        "features": [c.to_geojson_feature(include_staff_details=True) for c in complaints],
    }
