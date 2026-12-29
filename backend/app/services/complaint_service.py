"""Complaint lifecycle business logic."""

import re
from datetime import datetime, timezone

from sqlalchemy import or_

from app.ai.constants import normalize_category
from app.extensions import db
from app.models import (
    Complaint,
    ComplaintAssignment,
    ComplaintImage,
    ComplaintStatusHistory,
    ComplaintSupport,
    Department,
    Feedback,
    Municipality,
    PlatformSetting,
    PriorityHistory,
    User,
)
from app.services.ai_service import verify_complaint
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification, notify_admins
from app.services.queue_service import (
    auto_route_and_assign_complaint,
    compute_queue_score,
    generate_atomic_tracking_code,
)
from app.services.region_service import scope_complaint_query_for_user
from app.services.sla_service import compute_sla_deadline, get_category_sla_hours


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _extract_ward(ward: str | None, address_label: str | None) -> str | None:
    if ward and ward.strip():
        return ward.strip()[:120]
    if address_label:
        m = re.search(r"Ward\s*\d+(?:\s*-\s*[^,]+)?", address_label, flags=re.IGNORECASE)
        if m:
            return m.group(0).strip()[:120]
    return None


def get_setting_int(key: str, default: int) -> int:
    row = PlatformSetting.query.filter_by(key=key).first()
    if row:
        try:
            return int(float(row.value))
        except ValueError:
            pass
    return default


def generate_tracking_code() -> str:
    """Generate a guaranteed-unique tracking code like CFA-2026-000001."""
    return generate_atomic_tracking_code()


def create_complaint_record(
    *,
    citizen: User,
    title: str,
    category: str,
    description: str,
    latitude: float,
    longitude: float,
    address_label: str | None = None,
    ward: str | None = None,
    priority: str | None = None,
    image_filename: str | None = None,
    uploaded_images_meta: list[dict] | None = None,
    municipality: Municipality | None = None,
    ward_id: int | None = None,
    locality: str | None = None,
    postal_code: str | None = None,
    location_validated: bool = True,
    location_validation_method: str = "gps_radius",
) -> Complaint:
    """Create a complaint transactionally, attach ComplaintImage rows, log history, run AI."""
    canonical_cat = normalize_category(category)
    metas = list(uploaded_images_meta or [])
    primary_filename = image_filename or (metas[0]["stored_filename"] if metas else None)
    clean_address = (address_label or "").strip() or None
    muni = municipality or (db.session.get(Municipality, citizen.municipality_id) if citizen.municipality_id else None)

    now = _utcnow()
    initial_priority = priority or "normal"
    # Always compute server-side deadline: 2-day (48h) target, 3-day (72h) max standard
    sla_hours = get_category_sla_hours(canonical_cat, priority=initial_priority)
    if muni:
        muni_hours = muni.get_sla_hours(initial_priority)
        # Respect faster municipality setting, never exceed 72h AP max standard
        effective_hours = max(12, min(72, min(muni_hours, sla_hours) if initial_priority in ("urgent", "critical", "high") else sla_hours))
        from datetime import timedelta
        sla_deadline = now + timedelta(hours=effective_hours)
    else:
        sla_deadline = compute_sla_deadline(canonical_cat, now, priority=initial_priority)

    complaint = Complaint(
        tracking_code=generate_tracking_code(),
        citizen_id=citizen.id,
        municipality_id=muni.id if muni else citizen.municipality_id,
        ward_id=ward_id or citizen.ward_id,
        country=muni.country if muni else citizen.country,
        state=muni.state if muni else citizen.state,
        district=muni.district if muni else citizen.district,
        city=muni.city if muni else citizen.city,
        locality=(locality or "").strip() or citizen.locality,
        postal_code=(postal_code or "").strip() or citizen.postal_code,
        category=canonical_cat,
        title=title.strip(),
        description=description.strip(),
        latitude=latitude,
        longitude=longitude,
        address_label=clean_address,
        ward=_extract_ward(ward, clean_address) or citizen.ward_name,
        priority=initial_priority,
        citizen_priority=priority or "normal",
        location_validated=bool(location_validated),
        location_validation_method=location_validation_method,
        image_path=primary_filename,
        status="submitted",
        sla_deadline_at=sla_deadline,
        expected_resolution_at=sla_deadline,
        created_at=now,
    )
    db.session.add(complaint)
    db.session.flush()

    for meta in metas:
        db.session.add(
            ComplaintImage(
                complaint_id=complaint.id,
                image_type="evidence",
                stored_filename=meta["stored_filename"],
                original_filename=meta.get("original_filename"),
                mime_type=meta.get("mime_type"),
                file_size_bytes=meta.get("file_size_bytes", 0),
                sha256_hash=meta.get("sha256_hash"),
                category_snapshot=canonical_cat,
                uploaded_by_user_id=citizen.id,
            )
        )

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=citizen.id,
            status="submitted",
            note="Complaint submitted by citizen.",
        )
    )
    db.session.add(
        PriorityHistory(
            complaint_id=complaint.id,
            previous_priority=None,
            updated_priority=initial_priority,
            source="citizen",
            changed_by_user_id=citizen.id,
            reason="Initial priority recorded at complaint submission.",
        )
    )
    create_notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        event_type="submitted",
        alert_level="info",
        title=f"Complaint {complaint.tracking_code} Submitted",
        message=f"Your complaint '{complaint.title}' has been received. Expected resolution by {sla_deadline.strftime('%Y-%m-%d %H:%M UTC')}.",
        deadline_at=sla_deadline,
    )
    notify_admins(
        complaint_id=complaint.id,
        municipality_id=complaint.municipality_id,
        event_type="new_complaint",
        alert_level="info",
        title=f"New Complaint: {complaint.tracking_code}",
        message=f"{canonical_cat} reported in {muni.name if muni else 'your jurisdiction'} ({clean_address or 'location pinned'}).",
        action_required="Review AI verification and confirm officer assignment.",
        deadline_at=sla_deadline,
    )
    db.session.commit()

    verification = verify_complaint(
        complaint,
        actor_user_id=citizen.id,
        update_status=True,
        note_prefix="AI verification completed",
    )

    if verification.suggested_priority:
        complaint.ai_recommended_priority = verification.suggested_priority
        if not priority:
            complaint.priority = verification.suggested_priority
            # Recalculate faster deadline if AI upgraded urgency (never push deadline later)
            faster_deadline = compute_sla_deadline(canonical_cat, now, priority=complaint.priority)
            if faster_deadline < complaint.sla_deadline_at:
                complaint.sla_deadline_at = faster_deadline
                complaint.expected_resolution_at = faster_deadline
        complaint.queue_score = compute_queue_score(complaint)
        db.session.commit()

    # Stage 1: Automatic department routing & officer assignment for non-duplicate complaints.
    # Potential duplicates remain in `pending_review` for human verification.
    if (
        not bool(verification.is_duplicate)
        and complaint.department_id is None
        and complaint.assigned_officer_id is None
    ):
        try:
            auto_route_and_assign_complaint(complaint, actor_user_id=None)
        except Exception:
            db.session.rollback()

    return complaint


def apply_complaint_filters(query, *, user: User, filters: dict, requested_municipality_id=None):
    """Apply strict role-based & regional scoping plus query-string filters."""
    query, _err = scope_complaint_query_for_user(
        query, user=user, requested_municipality_id=requested_municipality_id
    )

    if status := filters.get("status"):
        query = query.filter(Complaint.status == status)
    if category := filters.get("category"):
        query = query.filter(Complaint.category == normalize_category(category))
    if priority := filters.get("priority"):
        query = query.filter(Complaint.priority == priority)
    if ward := (filters.get("ward") or "").strip():
        pattern_w = f"%{ward}%"
        query = query.filter(
            or_(Complaint.ward.ilike(pattern_w), Complaint.address_label.ilike(pattern_w))
        )
    if dept_id := filters.get("department_id"):
        try:
            query = query.filter(Complaint.department_id == int(dept_id))
        except (TypeError, ValueError):
            pass
    if date_from := (filters.get("date_from") or "").strip():
        try:
            dt_from = datetime.fromisoformat(date_from)
            query = query.filter(Complaint.created_at >= dt_from)
        except ValueError:
            pass
    if date_to := (filters.get("date_to") or "").strip():
        try:
            dt_to = datetime.fromisoformat(date_to)
            if len(date_to) == 10:
                dt_to = dt_to.replace(hour=23, minute=59, second=59)
            query = query.filter(Complaint.created_at <= dt_to)
        except ValueError:
            pass
    if search := (filters.get("search") or "").strip():
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Complaint.tracking_code.ilike(pattern),
                Complaint.title.ilike(pattern),
                Complaint.description.ilike(pattern),
                Complaint.address_label.ilike(pattern),
                Complaint.ward.ilike(pattern),
            )
        )
    return query


def get_complaint_by_identifier(identifier: str) -> Complaint | None:
    """Lookup complaint by integer ID or tracking code (e.g. CF-2026-001)."""
    cleaned = str(identifier).strip()
    if cleaned.isdigit():
        return db.session.get(Complaint, int(cleaned))
    return Complaint.query.filter_by(tracking_code=cleaned.upper()).first()


def assign_department_to_complaint(
    complaint: Complaint,
    *,
    department: Department,
    actor: User,
    assigned_officer: User | None = None,
    priority: str | None = None,
    note: str | None = None,
) -> Complaint:
    now = _utcnow()
    officer_changed = (
        (assigned_officer.id if assigned_officer else None) != complaint.assigned_officer_id
    )
    complaint.department_id = department.id
    complaint.assigned_officer_id = assigned_officer.id if assigned_officer else None
    if priority:
        complaint.priority = priority
    if officer_changed or complaint.assigned_at is None:
        complaint.assigned_at = now
        # Fresh acknowledgement window for the newly assigned officer (history preserved in ComplaintAssignment)
        complaint.acknowledged_at = None
        complaint.acknowledged_by_id = None
        complaint.ack_reminder_sent_at = None
        complaint.ack_escalated_at = None
        complaint.reassignment_requested = False
        if complaint.status in ("assigned", "in_progress") and not complaint.breach_alert_sent_at and not complaint.approaching_alert_sent_at:
            complaint.sla_status = "awaiting_acknowledgement"
    if complaint.status in ("submitted", "ai_verified", "pending_review"):
        complaint.status = "assigned"

    # Maintain ComplaintAssignment audit history (previous rows preserved with is_active=False)
    ComplaintAssignment.query.filter_by(
        complaint_id=complaint.id, is_active=True
    ).update({"is_active": False})
    db.session.add(
        ComplaintAssignment(
            complaint_id=complaint.id,
            department_id=department.id,
            officer_id=assigned_officer.id if assigned_officer else None,
            assigned_by_user_id=actor.id,
            note=(note or "").strip() or None,
            is_active=True,
            assigned_at=now,
        )
    )

    if assigned_officer:
        default_msg = (
            f"Assigned to {department.name} — Officer: {assigned_officer.full_name} "
            f"(priority: {complaint.priority})."
        )
        create_notification(
            user_id=assigned_officer.id,
            complaint_id=complaint.id,
            event_type="assigned",
            alert_level="info",
            title=f"Assigned: {complaint.tracking_code}",
            message=f"You have been assigned '{complaint.title}' ({complaint.priority} priority). Please acknowledge within 12 hours.",
            action_required="Acknowledge this complaint and start field action.",
            responsible_name=assigned_officer.full_name,
            deadline_at=complaint.sla_deadline_at,
        )
    else:
        default_msg = f"Assigned to {department.name} (priority: {complaint.priority})."

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=complaint.status,
            note=(note or "").strip() or default_msg,
            created_at=now,
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="assigned",
        alert_level="info",
        title=f"Complaint {complaint.tracking_code} Assigned",
        message=default_msg,
        responsible_name=assigned_officer.full_name if assigned_officer else department.name,
        deadline_at=complaint.sla_deadline_at,
    )
    record_audit_log(
        action="assign_complaint",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor.id,
        details={
            "department_id": department.id,
            "department_name": department.name,
            "assigned_officer_id": assigned_officer.id if assigned_officer else None,
            "priority": complaint.priority,
        },
    )
    db.session.commit()
    return complaint


def update_complaint_status(
    complaint: Complaint,
    *,
    new_status: str,
    actor: User,
    note: str | None = None,
    inspection_notes: str | None = None,
    resolution_notes: str | None = None,
    resolution_image_filename: str | None = None,
    resolution_images_meta: list[dict] | None = None,
) -> Complaint:
    metas = list(resolution_images_meta or [])
    primary_res = resolution_image_filename or (
        metas[-1]["stored_filename"] if metas else None
    )

    now = _utcnow()
    complaint.status = new_status
    if inspection_notes is not None:
        complaint.inspection_notes = inspection_notes.strip() or None
    if resolution_notes is not None:
        complaint.resolution_notes = resolution_notes.strip() or None
    if primary_res:
        complaint.resolution_image_path = primary_res
    if new_status == "in_progress" and not complaint.work_started_at:
        complaint.work_started_at = now
        if not complaint.acknowledged_at:
            complaint.acknowledged_at = now
            complaint.acknowledged_by_id = actor.id
        if not complaint.first_response_at:
            complaint.first_response_at = now
    if new_status == "resolved":
        complaint.resolved_at = now
        created = complaint.created_at or now
        complaint.sla_status = (
            "resolved_on_time"
            if (now - created).total_seconds() <= 72.0 * 3600.0
            else "resolved_late"
        )
    elif new_status in ("rejected", "withdrawn"):
        complaint.sla_status = new_status
    elif complaint.resolved_at is not None and new_status != "resolved":
        complaint.resolved_at = None

    for meta in metas:
        db.session.add(
            ComplaintImage(
                complaint_id=complaint.id,
                image_type="resolution",
                stored_filename=meta["stored_filename"],
                original_filename=meta.get("original_filename"),
                mime_type=meta.get("mime_type"),
                file_size_bytes=meta.get("file_size_bytes", 0),
                sha256_hash=meta.get("sha256_hash"),
                category_snapshot=complaint.category,
                uploaded_by_user_id=actor.id,
            )
        )

    parts = []
    if (note or "").strip():
        parts.append(note.strip())
    elif inspection_notes is not None and inspection_notes.strip():
        parts.append(f"Inspection updated: {inspection_notes.strip()[:180]}")
    else:
        parts.append(f"Status updated to '{new_status.replace('_', ' ').title()}'.")
    if primary_res:
        photo_count = len(metas) if metas else 1
        parts.append(
            f"Resolution photograph{'s' if photo_count > 1 else ''} uploaded ({photo_count})."
        )

    combined_note = " ".join(parts)[:500]
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=new_status,
            note=combined_note,
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type=new_status,
        alert_level="info",
        title=f"Update on {complaint.tracking_code}: {new_status.replace('_', ' ').title()}",
        message=combined_note,
        responsible_name=complaint.assigned_officer.full_name if complaint.assigned_officer else actor.full_name,
        deadline_at=complaint.sla_deadline_at,
    )
    if new_status == "pending_review" and ("more info" in combined_note.lower() or "information" in combined_note.lower()):
        create_notification(
            user_id=complaint.citizen_id,
            complaint_id=complaint.id,
            event_type="info_requested",
            title=f"Additional Info Requested: {complaint.tracking_code}",
            message=combined_note,
        )
    record_audit_log(
        action="status_update",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor.id,
        details={"new_status": new_status, "resolution_photos": len(metas)},
    )
    db.session.commit()
    return complaint


def withdraw_complaint(
    complaint: Complaint, *, citizen: User, reason: str
) -> Complaint:
    """Allow the owning citizen to withdraw an eligible (non-resolved) complaint."""
    clean_reason = reason.strip()
    now = _utcnow()
    complaint.status = "withdrawn"
    complaint.withdrawal_reason = clean_reason
    complaint.withdrawn_at = now

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=citizen.id,
            status="withdrawn",
            note=f"Withdrawn by citizen. Reason: {clean_reason}"[:500],
            created_at=now,
        )
    )
    create_notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        event_type="withdrawn",
        title=f"Complaint {complaint.tracking_code} Withdrawn",
        message=f"You withdrew this complaint. Reason: {clean_reason[:200]}",
    )
    notify_admins(
        complaint_id=complaint.id,
        event_type="withdrawn",
        title=f"Complaint Withdrawn: {complaint.tracking_code}",
        message=f"Withdrawn by citizen. Reason: {clean_reason[:200]}",
    )
    if complaint.assigned_officer_id:
        create_notification(
            user_id=complaint.assigned_officer_id,
            complaint_id=complaint.id,
            event_type="withdrawn",
            title=f"Complaint Withdrawn: {complaint.tracking_code}",
            message=f"Citizen withdrew '{complaint.title}'. Reason: {clean_reason[:200]}",
        )
    db.session.commit()
    return complaint


def submit_complaint_feedback(
    complaint: Complaint,
    *,
    citizen: User,
    rating: int,
    is_resolved_confirmed: bool,
    comment: str | None = None,
) -> Feedback:
    """Record or update citizen feedback & resolution confirmation."""
    fb = Feedback.query.filter_by(
        complaint_id=complaint.id, citizen_id=citizen.id
    ).first()
    clean_comment = (comment or "").strip() or None
    if fb:
        fb.rating = rating
        fb.is_resolved_confirmed = is_resolved_confirmed
        fb.comment = clean_comment
        fb.municipality_id = complaint.municipality_id
        fb.department_id = complaint.department_id
    else:
        fb = Feedback(
            complaint_id=complaint.id,
            municipality_id=complaint.municipality_id,
            department_id=complaint.department_id,
            citizen_id=citizen.id,
            category="complaint_resolution",
            rating=rating,
            is_resolved_confirmed=is_resolved_confirmed,
            comment=clean_comment,
            status="open",
        )
        db.session.add(fb)

    complaint.resolution_verified_by_citizen = is_resolved_confirmed
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=citizen.id,
            status=complaint.status,
            note=(
                f"Citizen confirmed resolution (Rating: {rating}/5)."
                if is_resolved_confirmed
                else f"Citizen reported resolution unsatisfactory (Rating: {rating}/5)."
            ),
        )
    )
    notify_admins(
        complaint_id=complaint.id,
        event_type="feedback",
        title=f"Feedback on {complaint.tracking_code} ({rating}/5)",
        message=(
            "Resolution confirmed by citizen."
            if is_resolved_confirmed
            else f"Citizen flagged resolution unsatisfactory: {clean_comment or 'Review requested.'}"
        ),
    )
    db.session.commit()
    return fb


def support_existing_complaint(complaint: Complaint, *, user: User) -> tuple[ComplaintSupport, bool]:
    """Allow a citizen to support an existing nearby complaint instead of duplicating."""
    existing = ComplaintSupport.query.filter_by(
        complaint_id=complaint.id, user_id=user.id
    ).first()
    if existing:
        return existing, False
    support = ComplaintSupport(complaint_id=complaint.id, user_id=user.id)
    db.session.add(support)
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=user.id,
            status=complaint.status,
            note="Supported by an additional resident reporting the same issue.",
        )
    )
    notify_admins(
        complaint_id=complaint.id,
        event_type="supported",
        title=f"Additional Resident Support: {complaint.tracking_code}",
        message=f"Another resident supported '{complaint.title}' to prioritize action.",
    )
    db.session.commit()
    return support, True


def override_complaint_priority(
    complaint: Complaint, *, actor: User, new_priority: str, reason: str, source: str = "admin_override"
) -> Complaint:
    """Allow administrator to approve or override AI priority with full audit history."""
    old_priority = complaint.priority
    clean_reason = reason.strip()
    now = _utcnow()
    complaint.priority = new_priority
    complaint.priority_override_reason = clean_reason
    complaint.priority_overridden_by_id = actor.id
    complaint.final_priority_approved = True
    complaint.priority_approved_by_id = actor.id
    complaint.priority_approved_at = now
    complaint.queue_score = compute_queue_score(complaint, now=now)

    db.session.add(
        PriorityHistory(
            complaint_id=complaint.id,
            previous_priority=old_priority,
            updated_priority=new_priority,
            ai_recommended_priority=complaint.ai_recommended_priority,
            source=source,
            changed_by_user_id=actor.id,
            reason=clean_reason[:600],
            created_at=now,
        )
    )
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=complaint.status,
            note=f"Priority changed from '{old_priority}' to '{new_priority}'. Reason: {clean_reason}"[:500],
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="priority_updated",
        title=f"Priority Updated: {complaint.tracking_code}",
        message=f"Priority set to {new_priority.upper()}. Reason: {clean_reason[:200]}",
    )
    if complaint.assigned_officer_id:
        create_notification(
            user_id=complaint.assigned_officer_id,
            complaint_id=complaint.id,
            event_type="priority_updated",
            title=f"Priority Changed to {new_priority.upper()}: {complaint.tracking_code}",
            message=f"Admin override reason: {clean_reason[:200]}",
        )
    record_audit_log(
        action="priority_override",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor.id,
        details={"old_priority": old_priority, "new_priority": new_priority, "reason": clean_reason},
    )
    db.session.commit()
    return complaint


def reopen_complaint(complaint: Complaint, *, citizen: User, reason: str) -> Complaint:
    """Allow owning citizen to reopen a resolved complaint if issue persists."""
    clean_reason = reason.strip()
    complaint.status = "in_progress"
    complaint.resolved_at = None
    complaint.resolution_verified_by_citizen = False
    complaint.reopened_count = int(complaint.reopened_count or 0) + 1

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=citizen.id,
            status="in_progress",
            note=f"Reopened by citizen (#{complaint.reopened_count}). Reason: {clean_reason}"[:500],
        )
    )
    notify_admins(
        complaint_id=complaint.id,
        event_type="reopened",
        title=f"Complaint Reopened: {complaint.tracking_code}",
        message=f"Citizen reopened resolved complaint. Reason: {clean_reason[:200]}",
    )
    if complaint.assigned_officer_id:
        create_notification(
            user_id=complaint.assigned_officer_id,
            complaint_id=complaint.id,
            event_type="reopened",
            title=f"Reopened: {complaint.tracking_code}",
            message=f"Citizen reported issue persists. Reason: {clean_reason[:200]}",
        )
    record_audit_log(
        action="reopen_complaint",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=citizen.id,
        details={"reopened_count": complaint.reopened_count, "reason": clean_reason},
    )
    db.session.commit()
    return complaint
