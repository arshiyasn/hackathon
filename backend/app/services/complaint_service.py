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
    PlatformSetting,
    User,
)
from app.services.ai_service import verify_complaint
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification, notify_admins
from app.services.sla_service import compute_sla_deadline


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
    """Generate a unique human-readable tracking code like CF-2026-001."""
    year = _utcnow().year
    prefix = f"CF-{year}-"
    existing_codes = (
        db.session.query(Complaint.tracking_code)
        .filter(Complaint.tracking_code.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (code,) in existing_codes:
        suffix = code.removeprefix(prefix)
        if suffix.isdigit():
            max_seq = max(max_seq, int(suffix))
    return f"{prefix}{max_seq + 1:03d}"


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
) -> Complaint:
    """Create a complaint, attach one or more ComplaintImage rows, log history, run AI."""
    canonical_cat = normalize_category(category)
    metas = list(uploaded_images_meta or [])
    primary_filename = image_filename or (metas[0]["stored_filename"] if metas else None)
    clean_address = (address_label or "").strip() or None

    now = _utcnow()
    complaint = Complaint(
        tracking_code=generate_tracking_code(),
        citizen_id=citizen.id,
        category=canonical_cat,
        title=title.strip(),
        description=description.strip(),
        latitude=latitude,
        longitude=longitude,
        address_label=clean_address,
        ward=_extract_ward(ward, clean_address),
        priority=priority or "medium",
        image_path=primary_filename,
        status="submitted",
        sla_deadline_at=compute_sla_deadline(canonical_cat, now),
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
    create_notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        event_type="submitted",
        title=f"Complaint {complaint.tracking_code} Submitted",
        message=f"Your complaint '{complaint.title}' has been received and queued for AI verification.",
    )
    notify_admins(
        complaint_id=complaint.id,
        event_type="new_complaint",
        title=f"New Complaint: {complaint.tracking_code}",
        message=f"{canonical_cat} reported at {clean_address or 'Kuppam'}.",
    )
    db.session.commit()

    verification = verify_complaint(
        complaint,
        actor_user_id=citizen.id,
        update_status=True,
        note_prefix="AI verification completed",
    )

    if not priority:
        from app.services.ai_assistant import compute_smart_priority

        smart = compute_smart_priority(
            category=canonical_cat,
            text=f"{title} {description}",
            nearby_similar_count=1 if verification.is_duplicate else 0,
        )
        complaint.priority = smart["priority"]
        db.session.commit()

    return complaint


def apply_complaint_filters(query, *, user: User, filters: dict):
    """Apply role-based scoping and query-string filters to a Complaint query."""
    if user.role == "citizen":
        query = query.filter(Complaint.citizen_id == user.id)
    elif user.role == "officer" and user.department_id:
        query = query.filter(Complaint.department_id == user.department_id)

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
    complaint.department_id = department.id
    complaint.assigned_officer_id = assigned_officer.id if assigned_officer else None
    if priority:
        complaint.priority = priority
    if complaint.status in ("submitted", "ai_verified", "pending_review"):
        complaint.status = "assigned"

    # Maintain ComplaintAssignment audit history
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
            title=f"Assigned: {complaint.tracking_code}",
            message=f"You have been assigned '{complaint.title}' ({complaint.priority} priority).",
        )
    else:
        default_msg = f"Assigned to {department.name} (priority: {complaint.priority})."

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor.id,
            status=complaint.status,
            note=(note or "").strip() or default_msg,
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="assigned",
        title=f"Complaint {complaint.tracking_code} Assigned",
        message=default_msg,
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

    complaint.status = new_status
    if inspection_notes is not None:
        complaint.inspection_notes = inspection_notes.strip() or None
    if resolution_notes is not None:
        complaint.resolution_notes = resolution_notes.strip() or None
    if primary_res:
        complaint.resolution_image_path = primary_res
    if new_status == "resolved":
        complaint.resolved_at = _utcnow()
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
        title=f"Update on {complaint.tracking_code}: {new_status.replace('_', ' ').title()}",
        message=combined_note,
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
    else:
        fb = Feedback(
            complaint_id=complaint.id,
            citizen_id=citizen.id,
            rating=rating,
            is_resolved_confirmed=is_resolved_confirmed,
            comment=clean_comment,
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
    complaint: Complaint, *, actor: User, new_priority: str, reason: str
) -> Complaint:
    """Allow administrator to override AI/rule-based priority with a recorded audit reason."""
    old_priority = complaint.priority
    clean_reason = reason.strip()
    complaint.priority = new_priority
    complaint.priority_override_reason = clean_reason
    complaint.priority_overridden_by_id = actor.id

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
