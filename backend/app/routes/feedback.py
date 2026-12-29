"""Citizen, officer, and administrator feedback management routes."""

from collections import defaultdict
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import (
    FEEDBACK_CATEGORIES,
    FEEDBACK_STATUSES,
    Complaint,
    Feedback,
)
from app.services.audit_service import record_audit_log
from app.services.complaint_service import get_complaint_by_identifier
from app.services.notification_service import create_notification
from app.services.region_service import (
    get_authorized_municipality_ids,
    resolve_admin_active_municipality_id,
)
from app.utils.decorators import get_current_user, role_required

feedback_bp = Blueprint("feedback", __name__, url_prefix="/api")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@feedback_bp.post("/feedback")
@role_required("citizen")
def submit_general_feedback():
    """Allow citizens to submit feedback for a complaint or general civic service experience."""
    user = get_current_user()
    body = request.get_json(silent=True) or {}

    try:
        rating = int(body.get("rating"))
    except (TypeError, ValueError):
        return jsonify({"error": "Rating must be an integer between 1 and 5."}), 400
    if not (1 <= rating <= 5):
        return jsonify({"error": "Rating must be between 1 and 5 stars."}), 400

    category = (body.get("category") or "other").strip().lower()
    if category not in FEEDBACK_CATEGORIES:
        return jsonify({"error": f"Invalid feedback category. Choose from: {', '.join(FEEDBACK_CATEGORIES)}"}), 400

    comment = (body.get("comment") or "").strip() or None
    if comment and len(comment) > 2000:
        return jsonify({"error": "Comment cannot exceed 2000 characters."}), 400

    complaint = None
    complaint_ref = body.get("complaint_id") or body.get("tracking_code")
    if complaint_ref not in (None, ""):
        complaint = get_complaint_by_identifier(str(complaint_ref))
        if not complaint:
            return jsonify({"error": "Referenced complaint not found."}), 404
        if complaint.citizen_id != user.id:
            return jsonify({"error": "You can only attach feedback to your own complaints."}), 403

    fb = Feedback(
        complaint_id=complaint.id if complaint else None,
        municipality_id=(complaint.municipality_id if complaint else user.municipality_id),
        department_id=(complaint.department_id if complaint else None),
        citizen_id=user.id,
        category=category,
        rating=rating,
        is_resolved_confirmed=bool(body.get("is_resolved_confirmed", True)),
        comment=comment,
        status="open",
    )
    db.session.add(fb)
    record_audit_log(
        action="feedback_submitted",
        entity_type="feedback",
        entity_id=complaint.tracking_code if complaint else "general",
        actor_user_id=user.id,
        details={"category": category, "rating": rating},
    )
    db.session.commit()
    return jsonify({"message": "Thank you! Your feedback has been submitted.", "feedback": fb.to_dict()}), 201


@feedback_bp.get("/feedback/my")
@role_required("citizen", "officer", "admin", "super_admin")
def list_my_feedback():
    user = get_current_user()
    rows = Feedback.query.filter_by(citizen_id=user.id).order_by(Feedback.created_at.desc()).all()
    return jsonify({"feedback": [r.to_dict() for r in rows]})


@feedback_bp.get("/admin/feedback")
@role_required("admin", "officer", "super_admin")
def list_admin_feedback():
    """Region-scoped feedback dashboard for admins, department-scoped for officers."""
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")

    q = Feedback.query
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
        q = q.filter(Feedback.municipality_id == muni_id)
    elif user.role == "super_admin" and req_muni:
        try:
            q = q.filter(Feedback.municipality_id == int(req_muni))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400
    elif user.role == "officer":
        if user.municipality_id:
            q = q.filter(Feedback.municipality_id == user.municipality_id)
        if user.department_id:
            assigned_ids = [
                c.id for c in Complaint.query.filter_by(assigned_officer_id=user.id).all()
            ]
            cond = Feedback.department_id == user.department_id
            if assigned_ids:
                cond = cond | Feedback.complaint_id.in_(assigned_ids)
            q = q.filter(cond)

    if cat := (request.args.get("category") or "").strip().lower():
        q = q.filter(Feedback.category == cat)
    if st := (request.args.get("status") or "").strip().lower():
        q = q.filter(Feedback.status == st)
    if rating_param := request.args.get("rating"):
        try:
            q = q.filter(Feedback.rating == int(rating_param))
        except (TypeError, ValueError):
            pass
    if date_from := (request.args.get("date_from") or "").strip():
        try:
            q = q.filter(Feedback.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to := (request.args.get("date_to") or "").strip():
        try:
            dt_to = datetime.fromisoformat(date_to)
            if len(date_to) == 10:
                dt_to = dt_to.replace(hour=23, minute=59, second=59)
            q = q.filter(Feedback.created_at <= dt_to)
        except ValueError:
            pass

    rows = q.order_by(Feedback.created_at.desc()).all()
    avg_rating = round(sum(r.rating for r in rows) / len(rows), 2) if rows else 0.0
    by_cat = defaultdict(lambda: {"count": 0, "rating_sum": 0, "low_ratings": 0})
    for r in rows:
        b = by_cat[r.category or "other"]
        b["count"] += 1
        b["rating_sum"] += r.rating
        if r.rating <= 2:
            b["low_ratings"] += 1

    recurring_issues = sorted(
        [
            {
                "category": k,
                "count": v["count"],
                "avg_rating": round(v["rating_sum"] / v["count"], 2),
                "low_ratings": v["low_ratings"],
            }
            for k, v in by_cat.items()
        ],
        key=lambda x: (-x["low_ratings"], x["avg_rating"]),
    )

    return jsonify(
        {
            "feedback": [r.to_dict() for r in rows],
            "total": len(rows),
            "avg_rating": avg_rating,
            "open_count": sum(1 for r in rows if (r.status or "open") == "open"),
            "recurring_issues": recurring_issues,
        }
    )


@feedback_bp.patch("/admin/feedback/<int:feedback_id>")
@role_required("admin", "super_admin")
def respond_to_feedback(feedback_id: int):
    user = get_current_user()
    fb = db.session.get(Feedback, feedback_id)
    if not fb:
        return jsonify({"error": "Feedback entry not found."}), 404

    if user.role == "admin":
        allowed = get_authorized_municipality_ids(user) or []
        if fb.municipality_id not in allowed:
            return jsonify({"error": "Access denied: feedback belongs to another region."}), 403

    body = request.get_json(silent=True) or {}
    if "status" in body:
        st = (body.get("status") or "").strip().lower()
        if st not in FEEDBACK_STATUSES:
            return jsonify({"error": f"Invalid status. Allowed: {', '.join(FEEDBACK_STATUSES)}"}), 400
        fb.status = st
    if "admin_response" in body:
        resp = (body.get("admin_response") or "").strip() or None
        fb.admin_response = resp
        fb.responded_by_user_id = user.id
        fb.responded_at = _utcnow()
        if fb.status == "open":
            fb.status = "reviewed"

    create_notification(
        user_id=fb.citizen_id,
        complaint_id=fb.complaint_id,
        event_type="feedback_response",
        title="Response to Your Feedback",
        message=(fb.admin_response or f"Your feedback has been marked as {fb.status}.")[:240],
    )
    record_audit_log(
        action="feedback_responded",
        entity_type="feedback",
        entity_id=fb.id,
        actor_user_id=user.id,
        details={"status": fb.status},
    )
    db.session.commit()
    return jsonify({"message": "Feedback updated.", "feedback": fb.to_dict()})
