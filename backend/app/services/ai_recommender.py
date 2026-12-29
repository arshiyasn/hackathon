"""Rule-based Smart Officer Assignment Recommender & Location Hotspot Analytics.

Transparently labeled as deterministic rule-based calculations (distinct from ML models).
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from app.ai.constants import CATEGORY_TO_DEPT_SLUG, normalize_category
from app.models import Complaint, Department, User


def recommend_officers_for_complaint(complaint: Complaint, limit: int = 5) -> dict:
    """Rank active officers by department/category match, current workload, and geographic affinity."""
    canonical_cat = normalize_category(complaint.category)
    preferred_slug = CATEGORY_TO_DEPT_SLUG.get(canonical_cat)
    preferred_dept = (
        Department.query.filter_by(slug=preferred_slug).first() if preferred_slug else None
    )
    target_dept_id = complaint.department_id or (preferred_dept.id if preferred_dept else None)

    officers_q = User.query.filter_by(role="officer", is_active=True)
    if complaint.municipality_id is not None:
        officers_q = officers_q.filter(User.municipality_id == complaint.municipality_id)
    officers = officers_q.all()
    active_statuses = ("submitted", "ai_verified", "pending_review", "assigned", "in_progress")

    ranked = []
    for officer in officers:
        workload = Complaint.query.filter(
            Complaint.assigned_officer_id == officer.id,
            Complaint.status.in_(active_statuses),
        ).count()
        resolved_count = Complaint.query.filter(
            Complaint.assigned_officer_id == officer.id,
            Complaint.status == "resolved",
        ).count()

        # Check past handling in the same ward/area
        ward_experience = 0
        if complaint.ward:
            ward_experience = Complaint.query.filter(
                Complaint.assigned_officer_id == officer.id,
                Complaint.ward == complaint.ward,
            ).count()

        score = 40  # base score for active availability
        reasons = []

        if target_dept_id and officer.department_id == target_dept_id:
            score += 40
            reasons.append("Exact department match for complaint category")
        elif officer.department_id is None:
            score += 20
            reasons.append("Cross-department field officer available")
        else:
            reasons.append("Different department (requires reassignment if selected)")

        # Lower active workload = higher score
        workload_bonus = max(0, 20 - workload * 4)
        score += workload_bonus
        reasons.append(f"{workload} active assigned complaint(s)")

        if ward_experience > 0:
            score += min(10, ward_experience * 2)
            reasons.append(f"Handled {ward_experience} complaint(s) in {complaint.ward}")

        if resolved_count > 0:
            reasons.append(f"{resolved_count} resolved complaint(s) historically")

        ranked.append(
            {
                "officer_id": officer.id,
                "full_name": officer.full_name,
                "email": officer.email,
                "designation": officer.designation or "Municipal Officer",
                "department_id": officer.department_id,
                "department_name": officer.department.name if officer.department else "All Departments",
                "active_workload": workload,
                "resolved_count": resolved_count,
                "recommendation_score": min(100, round(score)),
                "department_match": bool(
                    target_dept_id and officer.department_id == target_dept_id
                )
                or officer.department_id is None,
                "reasons": reasons,
            }
        )

    ranked.sort(key=lambda item: (-item["recommendation_score"], item["active_workload"], item["full_name"]))
    return {
        "method": "rule_based_weighted_scoring",
        "method_label": "Deterministic Rule-Based Recommender (category match + workload + area history)",
        "preferred_department_id": target_dept_id,
        "preferred_department_name": (
            preferred_dept.name if preferred_dept else (complaint.department.name if complaint.department else None)
        ),
        "recommendations": ranked[:limit],
    }


def get_location_hotspot_analytics(days: int = 90, municipality_id: int | None = None) -> dict:
    """Compute frequently reported locations, pending hotspots, and recurring categories."""
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    cq = Complaint.query.filter(Complaint.created_at >= cutoff)
    if municipality_id is not None:
        cq = cq.filter(Complaint.municipality_id == municipality_id)
    recent_complaints = cq.all()

    area_buckets: dict[str, dict] = defaultdict(
        lambda: {
            "area": "",
            "total": 0,
            "pending": 0,
            "resolved": 0,
            "withdrawn": 0,
            "critical_or_urgent": 0,
            "categories": defaultdict(int),
            "lat_sum": 0.0,
            "lng_sum": 0.0,
        }
    )

    for c in recent_complaints:
        key = c.ward or (c.address_label.split(",")[-1].strip() if c.address_label else "Unspecified Area")
        b = area_buckets[key]
        b["area"] = key
        b["total"] += 1
        if c.status == "resolved":
            b["resolved"] += 1
        elif c.status == "withdrawn":
            b["withdrawn"] += 1
        elif c.status != "rejected":
            b["pending"] += 1
        if c.priority in ("critical", "urgent"):
            b["critical_or_urgent"] += 1
        b["categories"][c.category] += 1
        b["lat_sum"] += float(c.latitude)
        b["lng_sum"] += float(c.longitude)

    hotspots = []
    for b in area_buckets.values():
        top_cat = max(b["categories"].items(), key=lambda x: x[1])[0] if b["categories"] else None
        hotspots.append(
            {
                "area": b["area"],
                "total": b["total"],
                "pending": b["pending"],
                "resolved": b["resolved"],
                "withdrawn": b["withdrawn"],
                "critical_or_urgent": b["critical_or_urgent"],
                "top_category": top_cat,
                "recurring": b["total"] >= 2,
                "center_lat": round(b["lat_sum"] / b["total"], 6),
                "center_lng": round(b["lng_sum"] / b["total"], 6),
            }
        )

    hotspots.sort(key=lambda h: (-h["pending"], -h["total"]))
    return {
        "method": "database_aggregation",
        "window_days": days,
        "total_complaints_in_window": len(recent_complaints),
        "hotspots": hotspots,
        "recurring_areas": [h for h in hotspots if h["recurring"]],
    }
