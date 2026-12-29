"""ComplaintEscalation model recording SLA overdue escalations."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ComplaintEscalation(db.Model):
    __tablename__ = "complaint_escalations"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_complaint_escalations_complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    escalation_level = db.Column(db.Integer, nullable=False, default=1)
    stage = db.Column(db.String(40), nullable=True, index=True)
    alert_key = db.Column(db.String(120), nullable=True, index=True)
    reason = db.Column(db.String(500), nullable=False)
    escalated_to_role = db.Column(db.String(40), nullable=False, default="admin")
    notified_officer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_complaint_escalations_officer_id", ondelete="SET NULL"),
        nullable=True,
    )
    triggered_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_complaint_escalations_trigger_id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    complaint = db.relationship("Complaint", back_populates="escalations")
    notified_officer = db.relationship("User", foreign_keys=[notified_officer_id])
    triggered_by = db.relationship("User", foreign_keys=[triggered_by_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "tracking_code": self.complaint.tracking_code if self.complaint else None,
            "escalation_level": self.escalation_level,
            "stage": self.stage,
            "alert_key": self.alert_key,
            "reason": self.reason,
            "escalated_to_role": self.escalated_to_role,
            "notified_officer_id": self.notified_officer_id,
            "notified_officer_name": (
                self.notified_officer.full_name if self.notified_officer else None
            ),
            "triggered_by_user_id": self.triggered_by_user_id,
            "triggered_by_name": self.triggered_by.full_name if self.triggered_by else "System SLA Monitor",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
