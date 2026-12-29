"""In-app notification service with strict regional scoping and duplicate protection."""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import AdminRegionPermission, Complaint, Notification, User


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def create_notification(
    *,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    complaint_id: int | None = None,
    alert_level: str = "info",
    action_required: str | None = None,
    responsible_name: str | None = None,
    deadline_at: datetime | None = None,
    dedup_window_hours: float | None = None,
    commit: bool = False,
) -> Notification | None:
    """Create a persistent in-app notification, optionally preventing duplicates."""
    if dedup_window_hours is not None and complaint_id is not None:
        existing_q = Notification.query.filter_by(
            user_id=user_id,
            complaint_id=complaint_id,
            event_type=event_type[:60],
        )
        if dedup_window_hours > 0:
            cutoff = _utcnow() - timedelta(hours=dedup_window_hours)
            existing_q = existing_q.filter(Notification.created_at >= cutoff)
        if existing_q.first():
            return None

    notif = Notification(
        user_id=user_id,
        complaint_id=complaint_id,
        event_type=event_type[:60],
        alert_level=(alert_level or "info")[:24],
        title=title[:160],
        message=message[:500],
        action_required=action_required[:255] if action_required else None,
        responsible_name=responsible_name[:160] if responsible_name else None,
        deadline_at=deadline_at,
        is_read=False,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def get_authorized_admins_for_municipality(municipality_id: int | None) -> list[User]:
    """Return active regional admins authorized for the given municipality (never other regions)."""
    if municipality_id is not None:
        perms = AdminRegionPermission.query.filter_by(municipality_id=municipality_id).all()
        admin_ids = {p.admin_user_id for p in perms}
        if admin_ids:
            return User.query.filter(
                User.id.in_(admin_ids),
                User.role == "admin",
                User.is_active.is_(True),
            ).all()
        # Fallback: notify active super_admins only if no regional admin is assigned yet
        return User.query.filter_by(role="super_admin", is_active=True).all()
    return User.query.filter(User.role.in_(("admin", "super_admin")), User.is_active.is_(True)).all()


def get_active_super_admins() -> list[User]:
    """Return all active platform super-administrators."""
    return User.query.filter_by(role="super_admin", is_active=True).all()


def notify_admins(
    *,
    event_type: str,
    title: str,
    message: str,
    complaint_id: int | None = None,
    municipality_id: int | None = None,
    alert_level: str = "info",
    action_required: str | None = None,
    responsible_name: str | None = None,
    deadline_at: datetime | None = None,
    dedup_window_hours: float | None = None,
    commit: bool = False,
) -> list[Notification]:
    """Notify only administrators authorized for the complaint's municipality."""
    target_muni_id = municipality_id
    if target_muni_id is None and complaint_id is not None:
        c = db.session.get(Complaint, complaint_id)
        if c:
            target_muni_id = c.municipality_id
            if deadline_at is None:
                deadline_at = c.sla_deadline_at
            if responsible_name is None and c.assigned_officer:
                responsible_name = c.assigned_officer.full_name

    admins = get_authorized_admins_for_municipality(target_muni_id)
    created = []
    for admin in admins:
        n = create_notification(
            user_id=admin.id,
            event_type=event_type,
            title=title,
            message=message,
            complaint_id=complaint_id,
            alert_level=alert_level,
            action_required=action_required,
            responsible_name=responsible_name,
            deadline_at=deadline_at,
            dedup_window_hours=dedup_window_hours,
            commit=False,
        )
        if n is not None:
            created.append(n)
    if commit:
        db.session.commit()
    return created


def notify_super_admins(
    *,
    event_type: str,
    title: str,
    message: str,
    complaint_id: int | None = None,
    alert_level: str = "high",
    action_required: str | None = None,
    responsible_name: str | None = None,
    deadline_at: datetime | None = None,
    dedup_window_hours: float | None = None,
    commit: bool = False,
) -> list[Notification]:
    """Notify all active platform Super Administrators for escalations & SLA breaches."""
    if complaint_id is not None and (deadline_at is None or responsible_name is None):
        c = db.session.get(Complaint, complaint_id)
        if c:
            if deadline_at is None:
                deadline_at = c.sla_deadline_at
            if responsible_name is None and c.assigned_officer:
                responsible_name = c.assigned_officer.full_name

    super_admins = get_active_super_admins()
    created = []
    for sa in super_admins:
        n = create_notification(
            user_id=sa.id,
            event_type=event_type,
            title=title,
            message=message,
            complaint_id=complaint_id,
            alert_level=alert_level,
            action_required=action_required,
            responsible_name=responsible_name,
            deadline_at=deadline_at,
            dedup_window_hours=dedup_window_hours,
            commit=False,
        )
        if n is not None:
            created.append(n)
    if commit:
        db.session.commit()
    return created
