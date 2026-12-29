"""SLA deadline calculation, overdue detection, and escalation management."""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import Category, Complaint, ComplaintEscalation, ComplaintStatusHistory
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification, notify_admins

DEFAULT_CATEGORY_SLA_HOURS = {
    "Garbage & Sanitation": 24,
    "Roads & Potholes": 72,
    "Water Supply": 24,
    "Electricity & Streetlights": 24,
    "Drainage & Sewage": 36,
    "Parks & Public Spaces": 96,
    "Other Civic Issues": 48,
}

ACTIVE_SLA_STATUSES = (
    "submitted",
    "ai_verified",
    "pending_review",
    "assigned",
    "in_progress",
)


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_category_sla_hours(category_name: str) -> int:
    cat = Category.query.filter_by(name=category_name).first()
    if cat and cat.sla_hours and cat.sla_hours > 0:
        return int(cat.sla_hours)
    return DEFAULT_CATEGORY_SLA_HOURS.get(category_name, 48)


def compute_sla_deadline(category_name: str, submitted_at: datetime | None = None) -> datetime:
    base = submitted_at or _utcnow()
    return base + timedelta(hours=get_category_sla_hours(category_name))


def backfill_sla_deadlines() -> dict:
    """Safely populate default category sla_hours and missing complaint SLA deadlines."""
    updated_categories = 0
    for cat in Category.query.all():
        if not cat.sla_hours or cat.sla_hours <= 0:
            cat.sla_hours = DEFAULT_CATEGORY_SLA_HOURS.get(cat.name, 48)
            updated_categories += 1

    updated_complaints = 0
    for c in Complaint.query.filter(Complaint.sla_deadline_at.is_(None)).all():
        c.sla_deadline_at = compute_sla_deadline(c.category, c.created_at or _utcnow())
        updated_complaints += 1

    db.session.commit()
    return {
        "updated_categories": updated_categories,
        "updated_complaints": updated_complaints,
    }


def check_and_escalate_overdue_complaints(actor_user_id: int | None = None, municipality_id: int | None = None) -> dict:
    """Identify overdue active complaints, escalate them, notify officers/admins, and log history."""
    now = _utcnow()
    q = Complaint.query.filter(
        Complaint.status.in_(ACTIVE_SLA_STATUSES),
        Complaint.sla_deadline_at.isnot(None),
        Complaint.sla_deadline_at < now,
    )
    if municipality_id is not None:
        q = q.filter(Complaint.municipality_id == municipality_id)
    overdue_rows = q.order_by(Complaint.sla_deadline_at.asc()).all()

    newly_escalated = []
    already_escalated = 0
    for c in overdue_rows:
        hours_overdue = round((now - c.sla_deadline_at).total_seconds() / 3600.0, 1)
        target_level = 2 if hours_overdue >= 48 else 1
        if c.is_escalated and (c.escalation_level or 0) >= target_level:
            already_escalated += 1
            continue

        reason = (
            f"SLA deadline exceeded by {hours_overdue} hour(s) "
            f"(category: {c.category}, deadline: {c.sla_deadline_at.strftime('%Y-%m-%d %H:%M UTC')})."
        )
        c.is_escalated = True
        c.escalated_at = now
        c.escalation_level = target_level
        c.escalation_reason = reason

        esc = ComplaintEscalation(
            complaint_id=c.id,
            escalation_level=target_level,
            reason=reason,
            escalated_to_role="admin",
            notified_officer_id=c.assigned_officer_id,
            triggered_by_user_id=actor_user_id,
        )
        db.session.add(esc)
        db.session.add(
            ComplaintStatusHistory(
                complaint_id=c.id,
                changed_by_user_id=actor_user_id,
                status=c.status,
                note=f"Escalated (Level {target_level}): {reason}",
            )
        )
        if c.assigned_officer_id:
            create_notification(
                user_id=c.assigned_officer_id,
                complaint_id=c.id,
                event_type="overdue",
                title=f"OVERDUE / Escalated: {c.tracking_code}",
                message=f"Action required urgently. {reason}",
            )
        notify_admins(
            complaint_id=c.id,
            event_type="escalated",
            title=f"SLA Escalation L{target_level}: {c.tracking_code}",
            message=f"{c.title} — {reason}",
        )
        create_notification(
            user_id=c.citizen_id,
            complaint_id=c.id,
            event_type="escalated",
            title=f"Complaint {c.tracking_code} Escalated",
            message="Your unresolved complaint has passed its target deadline and was escalated to higher municipal authority.",
        )
        record_audit_log(
            action="sla_escalate",
            entity_type="complaint",
            entity_id=c.tracking_code,
            actor_user_id=actor_user_id,
            details={"level": target_level, "hours_overdue": hours_overdue},
        )
        newly_escalated.append(c.tracking_code)

    db.session.commit()
    return {
        "checked_overdue_count": len(overdue_rows),
        "newly_escalated_count": len(newly_escalated),
        "newly_escalated_codes": newly_escalated,
        "already_escalated_count": already_escalated,
    }
