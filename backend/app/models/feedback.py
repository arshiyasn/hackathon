"""Citizen Feedback and Resolution Confirmation model."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Feedback(db.Model):
    __tablename__ = "feedback"
    __table_args__ = (
        db.UniqueConstraint("complaint_id", "citizen_id", name="uq_feedback_complaint_citizen"),
    )

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_feedback_complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    citizen_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_feedback_citizen_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rating = db.Column(db.Integer, nullable=False)
    is_resolved_confirmed = db.Column(db.Boolean, nullable=False, default=True)
    comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    complaint = db.relationship("Complaint", back_populates="feedbacks")
    citizen = db.relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "citizen_id": self.citizen_id,
            "citizen_name": self.citizen.full_name if self.citizen else None,
            "rating": self.rating,
            "is_resolved_confirmed": bool(self.is_resolved_confirmed),
            "comment": self.comment,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
