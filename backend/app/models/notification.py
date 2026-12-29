"""In-app Notification SQLAlchemy model."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_notifications_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_notifications_complaint_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    event_type = db.Column(db.String(60), nullable=False, index=True)
    alert_level = db.Column(db.String(24), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    action_required = db.Column(db.String(255), nullable=True)
    responsible_name = db.Column(db.String(160), nullable=True)
    deadline_at = db.Column(db.DateTime, nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User")
    complaint = db.relationship("Complaint")

    def to_dict(self) -> dict:
        c = self.complaint
        return {
            "id": self.id,
            "user_id": self.user_id,
            "complaint_id": self.complaint_id,
            "tracking_code": c.tracking_code if c else None,
            "complaint_title": c.title if c else None,
            "event_type": self.event_type,
            "alert_level": self.alert_level or "info",
            "title": self.title,
            "message": self.message,
            "action_required": self.action_required,
            "responsible_name": self.responsible_name or (c.assigned_officer.full_name if (c and c.assigned_officer) else None),
            "deadline_at": (
                self.deadline_at.isoformat()
                if self.deadline_at
                else (c.sla_deadline_at.isoformat() if (c and c.sla_deadline_at) else None)
            ),
            "is_read": bool(self.is_read),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
