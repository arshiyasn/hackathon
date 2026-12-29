"""In-app notification service with strict regional scoping for municipal admins."""

from app.extensions import db
from app.models import AdminRegionPermission, Complaint, Notification, User


def create_notification(
    *,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    complaint_id: int | None = None,
    commit: bool = False,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        complaint_id=complaint_id,
        event_type=event_type[:60],
        title=title[:160],
        message=message[:500],
        is_read=False,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def notify_admins(
    *,
    event_type: str,
    title: str,
    message: str,
    complaint_id: int | None = None,
    municipality_id: int | None = None,
    commit: bool = False,
) -> list[Notification]:
    """Notify only administrators authorized for the complaint's municipality (or all admins if unscoped)."""
    target_muni_id = municipality_id
    if target_muni_id is None and complaint_id is not None:
        c = db.session.get(Complaint, complaint_id)
        if c:
            target_muni_id = c.municipality_id

    if target_muni_id is not None:
        perms = AdminRegionPermission.query.filter_by(municipality_id=target_muni_id).all()
        admin_ids = {p.admin_user_id for p in perms}
        if admin_ids:
            admins = User.query.filter(User.id.in_(admin_ids), User.is_active.is_(True)).all()
        else:
            admins = User.query.filter_by(role="super_admin", is_active=True).all()
    else:
        admins = User.query.filter(User.role.in_(("admin", "super_admin")), User.is_active.is_(True)).all()

    created = [
        create_notification(
            user_id=admin.id,
            event_type=event_type,
            title=title,
            message=message,
            complaint_id=complaint_id,
            commit=False,
        )
        for admin in admins
    ]
    if commit:
        db.session.commit()
    return created
