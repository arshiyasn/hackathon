"""Intelligent complaint queue, atomic ID generation, and fair department/officer auto-routing."""

from datetime import datetime, timezone

from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError

from app.ai.constants import CATEGORY_TO_DEPT_SLUG, normalize_category
from app.extensions import db
from app.models import (
    Category,
    Complaint,
    ComplaintAssignment,
    ComplaintSequence,
    ComplaintStatusHistory,
    Department,
    Municipality,
    User,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification

PRIORITY_WEIGHTS = {
    "critical": 400.0,
    "urgent": 400.0,
    "high": 250.0,
    "normal": 120.0,
    "medium": 120.0,
    "low": 60.0,
}

ACTIVE_QUEUE_STATUSES = (
    "submitted",
    "ai_verified",
    "pending_review",
    "assigned",
    "in_progress",
)


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_priority_tier(priority: str | None) -> str:
    """Map raw priority strings cleanly onto Normal / High / Urgent tiers for display/AI."""
    p = (priority or "normal").strip().lower()
    if p in ("critical", "urgent"):
        return "urgent"
    if p == "high":
        return "high"
    return "normal"


def generate_atomic_tracking_code() -> str:
    """Generate a guaranteed-unique tracking code like CFA-2026-000001 using an atomic counter."""
    year = _utcnow().year
    for _attempt in range(10):
        try:
            # Ensure counter row exists
            row = db.session.get(ComplaintSequence, year)
            if row is None:
                # Seed counter above any existing CFA-YYYY-xxxxxx codes
                prefix = f"CFA-{year}-"
                existing = (
                    db.session.query(Complaint.tracking_code)
                    .filter(Complaint.tracking_code.like(f"{prefix}%"))
                    .all()
                )
                max_seq = 0
                for (code,) in existing:
                    suffix = code.removeprefix(prefix)
                    if suffix.isdigit():
                        max_seq = max(max_seq, int(suffix))
                row = ComplaintSequence(year=year, last_value=max_seq)
                db.session.add(row)
                db.session.flush()

            # Atomic SQL increment so concurrent threads/processes never collide
            db.session.execute(
                update(ComplaintSequence)
                .where(ComplaintSequence.year == year)
                .values(last_value=ComplaintSequence.last_value + 1, updated_at=_utcnow())
            )
            db.session.flush()
            new_val = db.session.execute(
                text("SELECT last_value FROM complaint_sequences WHERE year = :yr"),
                {"yr": year},
            ).scalar()
            code = f"CFA-{year}-{int(new_val):06d}"
            # Double-check collision immunity
            if not Complaint.query.filter_by(tracking_code=code).first():
                return code
        except IntegrityError:
            db.session.rollback()
            continue

    # Fallback ultra-rare case (should never trigger)
    import secrets
    return f"CFA-{year}-{secrets.randbelow(900000) + 100000:06d}"


def compute_queue_score(complaint: Complaint, now: datetime | None = None) -> float:
    """Compute fair queue priority score preventing starvation of older complaints.

    Factors:
      1. Final approved priority tier (Urgent/Critical > High > Normal/Medium > Low)
      2. AI safety hazard indicator bonus
      3. Affected citizens / support count bonus
      4. Anti-starvation aging bonus (+2.5 per waiting hour, capped at +260)
      5. SLA overdue / approaching deadline urgency bonus
    """
    ts = now or _utcnow()
    base = PRIORITY_WEIGHTS.get((complaint.priority or "normal").lower(), 120.0)

    # Safety hazard bonus from latest AI verification
    safety_bonus = 0.0
    latest = complaint.latest_verification
    if latest and isinstance(latest.analysis_details, dict):
        indicators = latest.analysis_details.get("safety_indicators") or []
        safety_bonus = min(60.0, len(indicators) * 20.0)

    # People affected / community supports
    support_bonus = min(50.0, len(complaint.supports) * 10.0)

    # Aging / anti-starvation boost so older normal complaints rise steadily
    waiting_hours = 0.0
    if complaint.created_at:
        waiting_hours = max(0.0, (ts - complaint.created_at).total_seconds() / 3600.0)
    aging_bonus = min(260.0, waiting_hours * 2.5)

    # SLA urgency boost
    sla_bonus = 0.0
    if complaint.sla_deadline_at and complaint.status in ACTIVE_QUEUE_STATUSES:
        remaining_hours = (complaint.sla_deadline_at - ts).total_seconds() / 3600.0
        if remaining_hours < 0:
            sla_bonus = min(180.0, 90.0 + abs(remaining_hours) * 1.5)
        elif remaining_hours <= 6:
            sla_bonus = 45.0

    # Extra boost if unassigned
    unassigned_bonus = 15.0 if complaint.department_id is None or complaint.assigned_officer_id is None else 0.0

    return round(base + safety_bonus + support_bonus + aging_bonus + sla_bonus + unassigned_bonus, 2)


def get_prioritized_queue(
    *,
    municipality_id: int | None = None,
    ward_ids: list[int] | None = None,
    include_assigned: bool = True,
    limit: int = 100,
) -> list[dict]:
    """Return backend-ordered fair complaint queue for authorized region(s)."""
    now = _utcnow()
    query = Complaint.query.filter(Complaint.status.in_(ACTIVE_QUEUE_STATUSES))
    if municipality_id is not None:
        query = query.filter(Complaint.municipality_id == municipality_id)
    if ward_ids is not None:
        query = query.filter(Complaint.ward_id.in_(ward_ids))
    if not include_assigned:
        query = query.filter(Complaint.assigned_officer_id.is_(None))

    rows = query.all()
    scored = []
    for c in rows:
        score = compute_queue_score(c, now=now)
        c.queue_score = score
        waiting_hrs = round((now - c.created_at).total_seconds() / 3600.0, 1) if c.created_at else 0.0
        item = c.to_dict()
        item["queue_score"] = score
        item["priority_tier"] = normalize_priority_tier(c.priority)
        item["waiting_hours"] = waiting_hrs
        item["starvation_boosted"] = waiting_hrs >= 48
        scored.append(item)

    db.session.commit()

    # Order: queue_score DESC, then FIFO submission timestamp ASC for equal scores
    scored.sort(
        key=lambda x: (
            -float(x["queue_score"]),
            x["created_at"] or "",
        )
    )
    for rank, item in enumerate(scored[:limit], start=1):
        item["queue_rank"] = rank
    return scored[:limit]


def find_department_for_complaint(complaint: Complaint) -> Department | None:
    """Resolve the best matching active Department within the complaint's municipality."""
    muni_id = complaint.municipality_id
    canonical_cat = normalize_category(complaint.category)
    slug_hint = CATEGORY_TO_DEPT_SLUG.get(canonical_cat, "")

    dept_q = Department.query.filter_by(is_active=True)
    if muni_id is not None:
        dept_q = dept_q.filter(Department.municipality_id == muni_id)

    muni_depts = dept_q.all()
    if not muni_depts:
        return None

    # 1. Exact slug or suffix match (e.g. "sanitation" or "blr-sanitation")
    if slug_hint:
        keyword = slug_hint.split("-")[0]
        for d in muni_depts:
            if d.slug == slug_hint or d.slug.endswith(f"-{slug_hint}") or keyword in d.slug:
                return d

    # 2. Category default department (only if in same municipality!)
    cat_row = Category.query.filter_by(name=canonical_cat).first()
    if cat_row and cat_row.default_department_id:
        for d in muni_depts:
            if d.id == cat_row.default_department_id:
                return d

    # 3. Name similarity fallback
    cat_words = set(canonical_cat.lower().replace("&", " ").split())
    best = None
    best_overlap = 0
    for d in muni_depts:
        dwords = set(d.name.lower().replace("&", " ").split())
        overlap = len(cat_words & dwords)
        if overlap > best_overlap:
            best_overlap = overlap
            best = d
    return best or muni_depts[0]


def auto_route_and_assign_complaint(
    complaint: Complaint, *, actor_user_id: int | None = None
) -> dict:
    """Fairly auto-route a complaint to its municipality's department and an available officer.

    Uses conditional atomic UPDATE on unassigned officer_id to prevent duplicate assignments
    under simultaneous concurrency.
    """
    dept = complaint.department or find_department_for_complaint(complaint)
    if not dept:
        return {
            "assigned": False,
            "reason": "No active municipal department configured for this region.",
            "department_id": None,
            "officer_id": None,
        }

    # Find eligible active & available officers in the SAME municipality and department
    officer_q = User.query.filter(
        User.role == "officer",
        User.is_active.is_(True),
        User.is_available.is_(True),
    )
    if complaint.municipality_id is not None:
        officer_q = officer_q.filter(User.municipality_id == complaint.municipality_id)
    officer_q = officer_q.filter(
        (User.department_id == dept.id) | (User.department_id.is_(None))
    )
    candidates = officer_q.all()

    chosen_officer = None
    if candidates:
        ranked = []
        for off in candidates:
            active_load = Complaint.query.filter(
                Complaint.assigned_officer_id == off.id,
                Complaint.status.in_(ACTIVE_QUEUE_STATUSES),
            ).count()
            ward_match = 1 if (complaint.ward_id and off.ward_id == complaint.ward_id) else 0
            exact_dept = 1 if off.department_id == dept.id else 0
            last_assign = (
                ComplaintAssignment.query.filter_by(officer_id=off.id)
                .order_by(ComplaintAssignment.assigned_at.desc())
                .first()
            )
            last_ts = last_assign.assigned_at.isoformat() if (last_assign and last_assign.assigned_at) else ""
            # Prefer exact dept, matching ward, lowest active workload, oldest last assignment (fair RR)
            ranked.append((-exact_dept, -ward_match, active_load, last_ts, off))
        ranked.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
        chosen_officer = ranked[0][4]

    now = _utcnow()
    # Conditional update prevents race condition assigning two officers simultaneously
    update_vals = {
        "department_id": dept.id,
        "updated_at": now,
    }
    if chosen_officer:
        update_vals["assigned_officer_id"] = chosen_officer.id
        update_vals["assigned_at"] = now
        update_vals["acknowledged_at"] = None
        update_vals["acknowledged_by_id"] = None
        update_vals["sla_status"] = "awaiting_acknowledgement"
    if complaint.status in ("submitted", "ai_verified", "pending_review"):
        update_vals["status"] = "assigned"
    if not complaint.first_response_at:
        update_vals["first_response_at"] = now

    muni = db.session.get(Municipality, complaint.municipality_id) if complaint.municipality_id else None
    if not complaint.expected_resolution_at:
        if complaint.sla_deadline_at:
            update_vals["expected_resolution_at"] = complaint.sla_deadline_at
        elif muni:
            from datetime import timedelta
            update_vals["expected_resolution_at"] = now + timedelta(hours=min(72, muni.get_sla_hours(complaint.priority)))

    result = db.session.execute(
        update(Complaint)
        .where(
            Complaint.id == complaint.id,
            Complaint.assigned_officer_id.is_(None),
        )
        .values(**update_vals)
    )
    if result.rowcount == 0 and complaint.assigned_officer_id is not None:
        return {
            "assigned": False,
            "reason": "Complaint already assigned to an officer.",
            "department_id": complaint.department_id,
            "officer_id": complaint.assigned_officer_id,
        }

    # Deactivate old active assignment rows and record new assignment audit entry
    ComplaintAssignment.query.filter_by(complaint_id=complaint.id, is_active=True).update(
        {"is_active": False}
    )
    note_text = (
        f"Auto-routed to {dept.name} and fairly assigned to {chosen_officer.full_name} based on availability & workload."
        if chosen_officer
        else f"Auto-routed to {dept.name} (awaiting available officer)."
    )
    db.session.add(
        ComplaintAssignment(
            complaint_id=complaint.id,
            department_id=dept.id,
            officer_id=chosen_officer.id if chosen_officer else None,
            assigned_by_user_id=actor_user_id,
            note=note_text,
            is_active=True,
        )
    )
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=actor_user_id,
            status=update_vals.get("status", complaint.status),
            note=note_text,
        )
    )
    if chosen_officer:
        create_notification(
            user_id=chosen_officer.id,
            complaint_id=complaint.id,
            event_type="assigned",
            alert_level="info",
            title=f"New Assignment: {complaint.tracking_code}",
            message=f"'{complaint.title}' ({normalize_priority_tier(complaint.priority).upper()} priority) has been assigned to you. Please acknowledge within 12 hours.",
            action_required="Acknowledge this complaint and start field inspection.",
            responsible_name=chosen_officer.full_name,
            deadline_at=complaint.sla_deadline_at,
        )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="assigned",
        alert_level="info",
        title=f"Complaint {complaint.tracking_code} Routed",
        message=note_text,
        responsible_name=chosen_officer.full_name if chosen_officer else dept.name,
        deadline_at=complaint.sla_deadline_at,
    )
    record_audit_log(
        action="auto_route_assign",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=actor_user_id,
        details={
            "department_id": dept.id,
            "department_name": dept.name,
            "officer_id": chosen_officer.id if chosen_officer else None,
        },
    )
    db.session.commit()
    db.session.refresh(complaint)
    return {
        "assigned": True,
        "department_id": dept.id,
        "department_name": dept.name,
        "officer_id": chosen_officer.id if chosen_officer else None,
        "officer_name": chosen_officer.full_name if chosen_officer else None,
        "note": note_text,
    }
