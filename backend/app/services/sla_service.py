"""5-Stage SLA Deadline, Acknowledgement, Automatic Alerting & Escalation Service.

Standard CivicFix AI Andhra Pradesh SLA Rules:
- Target resolution period: 48 hours (2 days)
- Maximum standard resolution period: 72 hours (3 days)
- Priority-adjusted deadlines:
    * critical / urgent: 24 hours (fast-track)
    * high: 36 hours
    * normal / medium: 48 hours (2-day standard target)
    * low: 72 hours (3-day maximum standard)
- 5-Stage Escalation Hierarchy (never auto-resolves complaints):
    * Stage 1: Complaint submitted -> notify assigned officer, authorized admin, and citizen
    * Stage 2: Not acknowledged within 12 hours -> reminder to officer & notify admin
    * Stage 3: Not acknowledged within 24 hours -> escalate to Super Administrator ("Unacknowledged Complaints")
    * Stage 4: Not resolved within 48 hours -> mark "Approaching SLA Breach", warn officer, admin, Super Admin & citizen
    * Stage 5: Not resolved within 72 hours -> mark "SLA Breached", high-priority escalation to Super Admin, admin, officer & citizen
"""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import (
    Category,
    Complaint,
    ComplaintEscalation,
    ComplaintStatusHistory,
    Department,
    User,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import (
    create_notification,
    get_authorized_admins_for_municipality,
    notify_admins,
    notify_super_admins,
)

# Policy constants (hours)
TARGET_RESOLUTION_HOURS = 48
MAX_STANDARD_RESOLUTION_HOURS = 72
ACK_REMINDER_HOURS = 12
ACK_ESCALATION_HOURS = 24

DEFAULT_CATEGORY_SLA_HOURS = {
    "Garbage & Sanitation": 48,
    "Roads & Potholes": 72,
    "Water Supply": 36,
    "Electricity & Streetlights": 36,
    "Drainage & Sewage": 48,
    "Parks & Public Spaces": 72,
    "Other Civic Issues": 48,
}

PRIORITY_SLA_HOURS = {
    "critical": 24,
    "urgent": 24,
    "high": 36,
    "normal": 48,
    "medium": 48,
    "low": 72,
}

ACTIVE_SLA_STATUSES = (
    "submitted",
    "ai_verified",
    "pending_review",
    "assigned",
    "in_progress",
)

TERMINAL_STATUSES = ("resolved", "rejected", "withdrawn")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_category_sla_hours(category_name: str, priority: str | None = None) -> int:
    """Compute effective SLA hours honoring category, priority, and 72h AP standard cap."""
    cat = Category.query.filter_by(name=category_name).first()
    cat_hours = (
        int(cat.sla_hours)
        if (cat and cat.sla_hours and cat.sla_hours > 0)
        else DEFAULT_CATEGORY_SLA_HOURS.get(category_name, TARGET_RESOLUTION_HOURS)
    )
    # Enforce max 72h standard cap
    cat_hours = min(MAX_STANDARD_RESOLUTION_HOURS, max(12, cat_hours))

    if priority:
        p_hours = PRIORITY_SLA_HOURS.get(priority.strip().lower(), TARGET_RESOLUTION_HOURS)
        return min(MAX_STANDARD_RESOLUTION_HOURS, min(cat_hours, p_hours))
    return cat_hours


def compute_sla_deadline(
    category_name: str,
    submitted_at: datetime | None = None,
    priority: str | None = None,
) -> datetime:
    """Compute server-side resolution deadline (2-day target, 3-day max standard)."""
    base = submitted_at or _utcnow()
    hours = get_category_sla_hours(category_name, priority=priority)
    return base + timedelta(hours=hours)


def _format_dt(dt: datetime | None) -> str:
    if not dt:
        return "Not set"
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def _assignment_epoch_key(complaint: Complaint) -> str:
    """Build an assignment-specific suffix so reassignments get fresh ack alerts without duplicating."""
    officer_part = complaint.assigned_officer_id or 0
    ts_part = int(complaint.assigned_at.timestamp()) if complaint.assigned_at else 0
    return f"o{officer_part}_t{ts_part}"


def _escalation_exists(complaint_id: int, alert_key: str) -> bool:
    return (
        ComplaintEscalation.query.filter_by(
            complaint_id=complaint_id, alert_key=alert_key
        ).first()
        is not None
    )


def _responsible_summary(complaint: Complaint) -> str:
    parts = []
    if complaint.assigned_officer:
        parts.append(f"Officer: {complaint.assigned_officer.full_name}")
    admins = get_authorized_admins_for_municipality(complaint.municipality_id)
    if admins:
        parts.append(f"Admin: {admins[0].full_name}")
    return " | ".join(parts) if parts else "Unassigned"


def backfill_sla_deadlines() -> dict:
    """Safely populate default category sla_hours and missing complaint SLA metadata."""
    updated_categories = 0
    for cat in Category.query.all():
        if not cat.sla_hours or cat.sla_hours <= 0 or cat.sla_hours > MAX_STANDARD_RESOLUTION_HOURS:
            cat.sla_hours = min(
                MAX_STANDARD_RESOLUTION_HOURS,
                DEFAULT_CATEGORY_SLA_HOURS.get(cat.name, TARGET_RESOLUTION_HOURS),
            )
            updated_categories += 1

    updated_complaints = 0
    for c in Complaint.query.all():
        changed = False
        if c.sla_deadline_at is None:
            c.sla_deadline_at = compute_sla_deadline(c.category, c.created_at or _utcnow(), c.priority)
            changed = True
        if c.expected_resolution_at is None:
            c.expected_resolution_at = c.sla_deadline_at
            changed = True
        if c.assigned_officer_id and c.assigned_at is None:
            c.assigned_at = c.created_at or _utcnow()
            changed = True
        metrics = c.compute_sla_metrics()
        if c.sla_status != metrics["sla_stage"]:
            c.sla_status = metrics["sla_stage"]
            changed = True
        if changed:
            updated_complaints += 1

    db.session.commit()
    return {
        "updated_categories": updated_categories,
        "updated_complaints": updated_complaints,
    }


def run_sla_monitoring_cycle(
    *,
    actor_user_id: int | None = None,
    municipality_id: int | None = None,
    now: datetime | None = None,
) -> dict:
    """Execute one idempotent 5-stage SLA monitoring and escalation pass.

    Safe to run repeatedly via the background scheduler or CLI cron without duplicating alerts.
    Accepts `now` override for deterministic testing.
    """
    ts = now or _utcnow()
    q = Complaint.query.filter(Complaint.status.in_(ACTIVE_SLA_STATUSES))
    if municipality_id is not None:
        q = q.filter(Complaint.municipality_id == municipality_id)

    active_rows = q.order_by(Complaint.created_at.asc()).all()

    summary = {
        "checked_active_count": len(active_rows),
        "checked_overdue_count": 0,
        "stage2_ack_reminders": [],
        "stage3_ack_escalations": [],
        "stage4_approaching_warnings": [],
        "stage5_breach_escalations": [],
        "newly_escalated_count": 0,
        "newly_escalated_codes": [],
        "already_escalated_count": 0,
        "ran_at": ts.isoformat(),
    }
    newly_escalated_set = set()

    for c in active_rows:
        # Ensure server-side deadline exists
        if not c.sla_deadline_at:
            c.sla_deadline_at = compute_sla_deadline(c.category, c.created_at or ts, c.priority)
            c.expected_resolution_at = c.sla_deadline_at

        created = c.created_at or ts
        elapsed_hours = max(0.0, (ts - created).total_seconds() / 3600.0)
        assign_base = c.assigned_at or (created if c.assigned_officer_id else None)
        unack_hours = (
            max(0.0, (ts - assign_base).total_seconds() / 3600.0)
            if (assign_base and not c.acknowledged_at)
            else 0.0
        )
        epoch = _assignment_epoch_key(c)
        resp_name = _responsible_summary(c)
        deadline_str = _format_dt(c.sla_deadline_at)
        is_past_deadline = ts > c.sla_deadline_at if c.sla_deadline_at else False
        if is_past_deadline or elapsed_hours >= MAX_STANDARD_RESOLUTION_HOURS:
            summary["checked_overdue_count"] += 1

        # ---- STAGE 2: Not acknowledged within 12 hours ----
        if c.assigned_officer_id and not c.acknowledged_at and unack_hours >= ACK_REMINDER_HOURS:
            s2_key = f"{c.id}:ack_12h:{epoch}"
            if not c.ack_reminder_sent_at and not _escalation_exists(c.id, s2_key):
                reason = (
                    f"Complaint {c.tracking_code} has not been acknowledged for "
                    f"{round(unack_hours, 1)} hour(s) since assignment (deadline: {deadline_str})."
                )
                c.ack_reminder_sent_at = ts
                db.session.add(
                    ComplaintEscalation(
                        complaint_id=c.id,
                        escalation_level=max(int(c.escalation_level or 0), 0),
                        stage="ack_reminder_12h",
                        alert_key=s2_key,
                        reason=reason,
                        escalated_to_role="officer",
                        notified_officer_id=c.assigned_officer_id,
                        triggered_by_user_id=actor_user_id,
                        created_at=ts,
                    )
                )
                db.session.add(
                    ComplaintStatusHistory(
                        complaint_id=c.id,
                        changed_by_user_id=actor_user_id,
                        status=c.status,
                        note=f"Stage 2 Reminder: {reason}",
                        created_at=ts,
                    )
                )
                create_notification(
                    user_id=c.assigned_officer_id,
                    complaint_id=c.id,
                    event_type="ack_reminder",
                    alert_level="warning",
                    title=f"Acknowledgement Reminder: {c.tracking_code}",
                    message=reason,
                    action_required="Acknowledge this complaint immediately and begin field inspection.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                notify_admins(
                    complaint_id=c.id,
                    municipality_id=c.municipality_id,
                    event_type="ack_reminder_admin",
                    alert_level="warning",
                    title=f"Awaiting Officer Ack (12h+): {c.tracking_code}",
                    message=f"{c.title} — {reason}",
                    action_required="Follow up with the assigned officer to acknowledge the grievance.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                record_audit_log(
                    action="sla_stage2_ack_reminder",
                    entity_type="complaint",
                    entity_id=c.tracking_code,
                    actor_user_id=actor_user_id,
                    details={"unack_hours": round(unack_hours, 1)},
                )
                summary["stage2_ack_reminders"].append(c.tracking_code)

        # ---- STAGE 3: Not acknowledged within 24 hours -> Escalate to Super Admin ----
        if c.assigned_officer_id and not c.acknowledged_at and unack_hours >= ACK_ESCALATION_HOURS:
            s3_key = f"{c.id}:ack_24h:{epoch}"
            if not c.ack_escalated_at and not _escalation_exists(c.id, s3_key):
                reason = (
                    f"Unacknowledged for {round(unack_hours, 1)} hour(s) since assignment. "
                    f"Escalated to Super Administrator ({resp_name})."
                )
                c.ack_escalated_at = ts
                c.is_escalated = True
                c.escalated_at = ts
                c.escalation_level = max(int(c.escalation_level or 0), 1)
                c.escalation_reason = reason[:500]
                if c.sla_status not in ("approaching_breach", "breached"):
                    c.sla_status = "unacknowledged"

                db.session.add(
                    ComplaintEscalation(
                        complaint_id=c.id,
                        escalation_level=1,
                        stage="ack_escalation_24h",
                        alert_key=s3_key,
                        reason=reason[:500],
                        escalated_to_role="super_admin",
                        notified_officer_id=c.assigned_officer_id,
                        triggered_by_user_id=actor_user_id,
                        created_at=ts,
                    )
                )
                db.session.add(
                    ComplaintStatusHistory(
                        complaint_id=c.id,
                        changed_by_user_id=actor_user_id,
                        status=c.status,
                        note=f"Stage 3 Escalation (Unacknowledged 24h+): {reason}"[:500],
                        created_at=ts,
                    )
                )
                notify_super_admins(
                    complaint_id=c.id,
                    event_type="unacknowledged_escalation",
                    alert_level="high",
                    title=f"Unacknowledged (24h+): {c.tracking_code}",
                    message=f"{c.title} — {reason}",
                    action_required="Review unacknowledged complaint, send reminder, or reassign to another officer.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                notify_admins(
                    complaint_id=c.id,
                    municipality_id=c.municipality_id,
                    event_type="unacknowledged_escalation",
                    alert_level="high",
                    title=f"Escalated to Super Admin (24h Unack): {c.tracking_code}",
                    message=reason,
                    action_required="Immediate follow-up or officer reassignment required.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                create_notification(
                    user_id=c.assigned_officer_id,
                    complaint_id=c.id,
                    event_type="unacknowledged_escalation",
                    alert_level="high",
                    title=f"URGENT: Unacknowledged Escalation {c.tracking_code}",
                    message=f"Escalated to Super Administrator after {round(unack_hours, 1)}h without acknowledgement.",
                    action_required="Acknowledge immediately and provide delay explanation.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                record_audit_log(
                    action="sla_stage3_unack_escalation",
                    entity_type="complaint",
                    entity_id=c.tracking_code,
                    actor_user_id=actor_user_id,
                    details={"unack_hours": round(unack_hours, 1)},
                )
                summary["stage3_ack_escalations"].append(c.tracking_code)
                newly_escalated_set.add(c.tracking_code)

        # ---- STAGE 4: Not resolved within 48 hours -> Approaching SLA Breach ----
        if (elapsed_hours >= TARGET_RESOLUTION_HOURS or is_past_deadline) and elapsed_hours < MAX_STANDARD_RESOLUTION_HOURS:
            s4_key = f"{c.id}:approaching_48h"
            if not c.approaching_alert_sent_at and not _escalation_exists(c.id, s4_key):
                reason = (
                    f"Complaint unresolved for {round(elapsed_hours, 1)} hour(s). "
                    f"Marked as Approaching SLA Breach (max standard deadline: 72h, target: {deadline_str})."
                )
                c.approaching_alert_sent_at = ts
                c.sla_status = "approaching_breach"
                db.session.add(
                    ComplaintEscalation(
                        complaint_id=c.id,
                        escalation_level=max(int(c.escalation_level or 0), 1),
                        stage="approaching_48h",
                        alert_key=s4_key,
                        reason=reason[:500],
                        escalated_to_role="admin",
                        notified_officer_id=c.assigned_officer_id,
                        triggered_by_user_id=actor_user_id,
                        created_at=ts,
                    )
                )
                db.session.add(
                    ComplaintStatusHistory(
                        complaint_id=c.id,
                        changed_by_user_id=actor_user_id,
                        status=c.status,
                        note=f"Stage 4 Warning (Approaching SLA Breach): {reason}"[:500],
                        created_at=ts,
                    )
                )
                if c.assigned_officer_id:
                    create_notification(
                        user_id=c.assigned_officer_id,
                        complaint_id=c.id,
                        event_type="approaching_breach",
                        alert_level="warning",
                        title=f"Approaching SLA Breach: {c.tracking_code}",
                        message=reason,
                        action_required="Prioritize resolution immediately before the 72-hour breach deadline.",
                        responsible_name=resp_name,
                        deadline_at=c.sla_deadline_at,
                    )
                notify_admins(
                    complaint_id=c.id,
                    municipality_id=c.municipality_id,
                    event_type="approaching_breach",
                    alert_level="warning",
                    title=f"Approaching SLA Breach (48h+): {c.tracking_code}",
                    message=f"{c.title} — {reason}",
                    action_required="Review progress with officer and intervene to avoid SLA breach.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                notify_super_admins(
                    complaint_id=c.id,
                    event_type="approaching_breach",
                    alert_level="warning",
                    title=f"Approaching SLA Breach: {c.tracking_code}",
                    message=f"{c.title} — {reason}",
                    action_required="Monitor complaint nearing its 72-hour resolution ceiling.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                create_notification(
                    user_id=c.citizen_id,
                    complaint_id=c.id,
                    event_type="approaching_deadline",
                    alert_level="warning",
                    title=f"Deadline Update: {c.tracking_code}",
                    message="Your complaint is approaching its resolution deadline. Municipal authorities have been notified to expedite action.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                record_audit_log(
                    action="sla_escalate",
                    entity_type="complaint",
                    entity_id=c.tracking_code,
                    actor_user_id=actor_user_id,
                    details={"stage": "approaching_48h", "elapsed_hours": round(elapsed_hours, 1)},
                )
                summary["stage4_approaching_warnings"].append(c.tracking_code)
                newly_escalated_set.add(c.tracking_code)

        # ---- STAGE 5: Not resolved within 72 hours -> SLA Breached ----
        if elapsed_hours >= MAX_STANDARD_RESOLUTION_HOURS:
            s5_key = f"{c.id}:breach_72h"
            if not c.breach_alert_sent_at and not _escalation_exists(c.id, s5_key):
                reason = (
                    f"SLA Breached: complaint unresolved for {round(elapsed_hours, 1)} hour(s), "
                    f"exceeding the 72-hour maximum standard period (deadline: {deadline_str})."
                )
                c.breach_alert_sent_at = ts
                c.sla_status = "breached"
                c.is_escalated = True
                c.escalated_at = ts
                c.escalation_level = 2
                c.escalation_reason = reason[:500]
                db.session.add(
                    ComplaintEscalation(
                        complaint_id=c.id,
                        escalation_level=2,
                        stage="breach_72h",
                        alert_key=s5_key,
                        reason=reason[:500],
                        escalated_to_role="super_admin",
                        notified_officer_id=c.assigned_officer_id,
                        triggered_by_user_id=actor_user_id,
                        created_at=ts,
                    )
                )
                db.session.add(
                    ComplaintStatusHistory(
                        complaint_id=c.id,
                        changed_by_user_id=actor_user_id,
                        status=c.status,
                        note=f"Stage 5 Critical (SLA Breached): {reason}"[:500],
                        created_at=ts,
                    )
                )
                if c.assigned_officer_id:
                    create_notification(
                        user_id=c.assigned_officer_id,
                        complaint_id=c.id,
                        event_type="sla_breached",
                        alert_level="critical",
                        title=f"SLA BREACHED: {c.tracking_code}",
                        message=reason,
                        action_required="Submit immediate resolution plan and delay reason to your administrator.",
                        responsible_name=resp_name,
                        deadline_at=c.sla_deadline_at,
                    )
                notify_admins(
                    complaint_id=c.id,
                    municipality_id=c.municipality_id,
                    event_type="sla_breached",
                    alert_level="critical",
                    title=f"SLA BREACHED (72h+): {c.tracking_code}",
                    message=f"{c.title} — {reason}",
                    action_required="Review delay immediately, document delay reason, and resolve or reassign.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                notify_super_admins(
                    complaint_id=c.id,
                    event_type="sla_breached",
                    alert_level="critical",
                    title=f"CRITICAL SLA BREACH: {c.tracking_code}",
                    message=f"{c.title} — {reason}",
                    action_required="Executive escalation: inspect responsible admin/officer and reassign if needed.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                create_notification(
                    user_id=c.citizen_id,
                    complaint_id=c.id,
                    event_type="sla_breached",
                    alert_level="high",
                    title=f"Complaint {c.tracking_code} Exceeded Deadline",
                    message="Your complaint has exceeded the maximum 3-day resolution period and has been escalated to the Super Administrator for priority action.",
                    responsible_name=resp_name,
                    deadline_at=c.sla_deadline_at,
                )
                record_audit_log(
                    action="sla_escalate",
                    entity_type="complaint",
                    entity_id=c.tracking_code,
                    actor_user_id=actor_user_id,
                    details={"stage": "breach_72h", "level": 2, "elapsed_hours": round(elapsed_hours, 1)},
                )
                summary["stage5_breach_escalations"].append(c.tracking_code)
                newly_escalated_set.add(c.tracking_code)
            else:
                summary["already_escalated_count"] += 1

        # Keep stored sla_status synchronized with live metrics (never auto-resolves)
        live_stage = c.compute_sla_metrics(now=ts)["sla_stage"]
        if c.sla_status != live_stage and c.sla_status != "breached":
            c.sla_status = live_stage

    db.session.commit()
    summary["newly_escalated_codes"] = sorted(newly_escalated_set)
    summary["newly_escalated_count"] = len(newly_escalated_set)
    return summary


def check_and_escalate_overdue_complaints(
    actor_user_id: int | None = None,
    municipality_id: int | None = None,
    now: datetime | None = None,
) -> dict:
    """Backward-compatible wrapper invoking the full 5-stage SLA monitoring cycle."""
    return run_sla_monitoring_cycle(
        actor_user_id=actor_user_id,
        municipality_id=municipality_id,
        now=now,
    )


def send_sla_reminder(complaint: Complaint, *, actor: User, note: str | None = None) -> dict:
    """Manually send an SLA follow-up reminder to assigned officer and responsible admin."""
    now = _utcnow()
    complaint.last_reminder_sent_at = now
    msg = (note or "").strip() or (
        f"Manual SLA reminder sent by {actor.full_name} for {complaint.tracking_code} "
        f"(status: {complaint.status}, deadline: {_format_dt(complaint.sla_deadline_at)})."
    )
    resp_name = _responsible_summary(complaint)

    recipients = []
    if complaint.assigned_officer_id:
        create_notification(
            user_id=complaint.assigned_officer_id,
            complaint_id=complaint.id,
            event_type="manual_reminder",
            alert_level="warning",
            title=f"SLA Reminder: {complaint.tracking_code}",
            message=msg,
            action_required="Update complaint progress and resolve before deadline.",
            responsible_name=resp_name,
            deadline_at=complaint.sla_deadline_at,
        )
        recipients.append(complaint.assigned_officer.full_name if complaint.assigned_officer else f"officer:{complaint.assigned_officer_id}")

    if actor.role == "super_admin":
        notify_admins(
            complaint_id=complaint.id,
            municipality_id=complaint.municipality_id,
            event_type="manual_reminder",
            alert_level="warning",
            title=f"Super Admin Reminder: {complaint.tracking_code}",
            message=msg,
            action_required="Ensure timely resolution and report delay reasons if overdue.",
            responsible_name=resp_name,
            deadline_at=complaint.sla_deadline_at,
        )
        recipients.append("Authorized Municipal Admin(s)")

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=complaint.status,
            note=f"Reminder sent by {actor.full_name}: {msg}"[:500],
            created_at=now,
        )
    )
    record_audit_log(
        action="sla_manual_reminder",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor.id,
        details={"recipients": recipients, "note": msg[:200]},
    )
    db.session.commit()
    return {"sent_at": now.isoformat(), "recipients": recipients, "message": msg}


def record_delay_reason(complaint: Complaint, *, actor: User, reason: str) -> Complaint:
    """Record an administrator/officer explanation for a delayed complaint."""
    clean = reason.strip()
    complaint.delay_reason = clean[:1500]
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=complaint.status,
            note=f"Delay reason recorded by {actor.full_name}: {clean}"[:500],
        )
    )
    record_audit_log(
        action="sla_delay_reason_recorded",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor.id,
        details={"reason": clean[:250]},
    )
    db.session.commit()
    return complaint


def manual_escalate_to_super_admin(complaint: Complaint, *, actor: User, reason: str) -> ComplaintEscalation:
    """Allow a regional administrator to manually escalate an unresolved complaint to Super Admin."""
    now = _utcnow()
    clean = reason.strip()
    complaint.is_escalated = True
    complaint.escalated_at = now
    complaint.escalation_level = max(int(complaint.escalation_level or 0), 2)
    complaint.escalation_reason = clean[:500]
    resp_name = _responsible_summary(complaint)

    esc = ComplaintEscalation(
        complaint_id=complaint.id,
        escalation_level=complaint.escalation_level,
        stage="manual_escalation",
        alert_key=f"{complaint.id}:manual:{int(now.timestamp())}",
        reason=clean[:500],
        escalated_to_role="super_admin",
        notified_officer_id=complaint.assigned_officer_id,
        triggered_by_user_id=actor.id,
        created_at=now,
    )
    db.session.add(esc)
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=complaint.status,
            note=f"Manually escalated to Super Admin by {actor.full_name}: {clean}"[:500],
            created_at=now,
        )
    )
    notify_super_admins(
        complaint_id=complaint.id,
        event_type="manual_escalation",
        alert_level="critical",
        title=f"Admin Escalation: {complaint.tracking_code}",
        message=f"{actor.full_name} escalated '{complaint.title}': {clean}",
        action_required="Review escalated complaint and coordinate resolution or reassignment.",
        responsible_name=resp_name,
        deadline_at=complaint.sla_deadline_at,
    )
    record_audit_log(
        action="sla_manual_escalation",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor.id,
        details={"reason": clean[:250]},
    )
    db.session.commit()
    return esc


def get_sla_monitoring_summary(
    *,
    municipality_id: int | None = None,
    ward_ids: list[int] | None = None,
    include_lists: bool = True,
    now: datetime | None = None,
) -> dict:
    """Build real-time SLA monitoring KPIs, department/officer breakdowns & categorized queues."""
    ts = now or _utcnow()
    q = Complaint.query
    if municipality_id is not None:
        q = q.filter(Complaint.municipality_id == municipality_id)
    if ward_ids is not None:
        q = q.filter(Complaint.ward_id.in_(ward_ids))

    rows = q.order_by(Complaint.created_at.desc()).all()

    total_received = len(rows)
    resolved_rows = [c for c in rows if c.status == "resolved"]
    resolved_within_2d = 0
    resolution_hours_list = []

    newly_assigned = []
    awaiting_ack = []
    unacknowledged_24h = []
    approaching_breach = []
    overdue = []
    sla_breached = []
    escalated_list = []

    dept_pending_map = {}
    officer_pending_map = {}

    for c in rows:
        metrics = c.compute_sla_metrics(now=ts)
        if c.status == "resolved":
            if metrics["resolved_within_2_days"]:
                resolved_within_2d += 1
            if c.resolved_at and c.created_at and c.resolved_at >= c.created_at:
                resolution_hours_list.append((c.resolved_at - c.created_at).total_seconds() / 3600.0)
            continue
        if c.status in TERMINAL_STATUSES:
            continue

        # Active complaint breakdowns
        dept_name = c.department.name if c.department else "Unassigned"
        dept_pending_map[dept_name] = dept_pending_map.get(dept_name, 0) + 1

        off_key = c.assigned_officer_id or 0
        if off_key not in officer_pending_map:
            officer_pending_map[off_key] = {
                "officer_id": c.assigned_officer_id,
                "officer_name": c.assigned_officer.full_name if c.assigned_officer else "Unassigned",
                "department_name": dept_name,
                "pending_count": 0,
                "unacknowledged_count": 0,
                "overdue_count": 0,
            }
        officer_pending_map[off_key]["pending_count"] += 1

        item = c.to_dict() if include_lists else None
        if c.status == "assigned" and not c.acknowledged_at:
            newly_assigned.append(item or c)
        if metrics["is_awaiting_acknowledgement"]:
            awaiting_ack.append(item or c)
            officer_pending_map[off_key]["unacknowledged_count"] += 1
        if metrics["is_unacknowledged_24h"]:
            unacknowledged_24h.append(item or c)
        if metrics["is_approaching_breach"]:
            approaching_breach.append(item or c)
        if metrics["is_overdue"]:
            overdue.append(item or c)
            officer_pending_map[off_key]["overdue_count"] += 1
        if metrics["is_breached"]:
            sla_breached.append(item or c)
        if c.is_escalated:
            escalated_list.append(item or c)

    avg_res_hours = (
        round(sum(resolution_hours_list) / len(resolution_hours_list), 1)
        if resolution_hours_list
        else 0.0
    )

    esc_q = ComplaintEscalation.query.order_by(ComplaintEscalation.created_at.desc()).limit(150).all()
    if municipality_id is not None:
        esc_history = [
            e.to_dict()
            for e in esc_q
            if e.complaint and e.complaint.municipality_id == municipality_id
        ]
    else:
        esc_history = [e.to_dict() for e in esc_q]

    from app.services.sla_scheduler import get_scheduler_status

    return {
        "kpis": {
            "total_received": total_received,
            "resolved_total": len(resolved_rows),
            "resolved_within_2_days": resolved_within_2d,
            "newly_assigned": len(newly_assigned),
            "awaiting_acknowledgement": len(awaiting_ack),
            "unacknowledged_24h": len(unacknowledged_24h),
            "approaching_deadline": len(approaching_breach),
            "overdue_complaints": len(overdue),
            "sla_breached": len(sla_breached),
            "escalated_count": len(escalated_list),
            "avg_resolution_hours": avg_res_hours,
        },
        "policy": {
            "target_resolution_hours": TARGET_RESOLUTION_HOURS,
            "max_standard_resolution_hours": MAX_STANDARD_RESOLUTION_HOURS,
            "ack_reminder_hours": ACK_REMINDER_HOURS,
            "ack_escalation_hours": ACK_ESCALATION_HOURS,
            "priority_hours": PRIORITY_SLA_HOURS,
        },
        "department_pending": sorted(
            [{"department_name": k, "pending_count": v} for k, v in dept_pending_map.items()],
            key=lambda x: -x["pending_count"],
        ),
        "officer_pending": sorted(
            officer_pending_map.values(),
            key=lambda x: (-x["overdue_count"], -x["pending_count"]),
        ),
        "unacknowledged_complaints": unacknowledged_24h if include_lists else [],
        "awaiting_acknowledgement_complaints": awaiting_ack if include_lists else [],
        "approaching_complaints": approaching_breach if include_lists else [],
        "overdue_complaints": overdue if include_lists else [],
        "breached_complaints": sla_breached if include_lists else [],
        "escalated_complaints": escalated_list if include_lists else [],
        "newly_assigned_complaints": newly_assigned if include_lists else [],
        "escalation_history": esc_history,
        "scheduler": get_scheduler_status(),
        "external_notifications": {
            "email_configured": False,
            "sms_configured": False,
            "note": "In-app persistent notifications are active. SMTP email and SMS gateways require environment credentials before enabling external delivery.",
        },
    }
