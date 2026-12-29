"""Priority audit history and transactional complaint sequence models."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PriorityHistory(db.Model):
    __tablename__ = "priority_history"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_priority_history_complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_priority = db.Column(db.String(24), nullable=True)
    updated_priority = db.Column(db.String(24), nullable=False)
    ai_recommended_priority = db.Column(db.String(24), nullable=True)
    source = db.Column(db.String(32), nullable=False, default="admin_override")
    changed_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_priority_history_user_id", ondelete="SET NULL"),
        nullable=True,
    )
    reason = db.Column(db.String(600), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    complaint = db.relationship("Complaint", back_populates="priority_history")
    changed_by = db.relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "previous_priority": self.previous_priority,
            "updated_priority": self.updated_priority,
            "ai_recommended_priority": self.ai_recommended_priority,
            "source": self.source,
            "changed_by_user_id": self.changed_by_user_id,
            "changed_by_name": self.changed_by.full_name if self.changed_by else "System",
            "changed_by_role": self.changed_by.role if self.changed_by else "system",
            "reason": self.reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ComplaintSequence(db.Model):
    """Atomic yearly sequence counter for race-free complaint ID generation (CFA-YYYY-NNNNNN)."""

    __tablename__ = "complaint_sequences"

    year = db.Column(db.Integer, primary_key=True)
    last_value = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
