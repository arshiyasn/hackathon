"""In-app notification service for CivicFix AI lifecycle events."""

from app.extensions import db
from app.models import Notification, User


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
    commit: bool = False,
) -> list[Notification]:
    admins = User.query.filter_by(role="admin", is_active=True).all()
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
