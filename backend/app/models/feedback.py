"""Feedback model supporting both complaint-linked and general platform feedback."""

from datetime import datetime, timezone

from app.extensions import db

FEEDBACK_CATEGORIES = (
    "complaint_registration",
    "complaint_resolution",
    "staff_behaviour",
    "officer_response",
    "website_experience",
    "ai_verification",
    "other",
)

FEEDBACK_STATUSES = ("open", "reviewed", "resolved")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_feedback_complaint_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_feedback_municipality_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", name="fk_feedback_department_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    citizen_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_feedback_citizen_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category = db.Column(
        db.String(48), nullable=False, default="complaint_resolution", server_default="complaint_resolution", index=True
    )
    rating = db.Column(db.Integer, nullable=False)
    is_resolved_confirmed = db.Column(db.Boolean, nullable=False, default=True)
    comment = db.Column(db.Text, nullable=True)
    status = db.Column(
        db.String(24), nullable=False, default="open", server_default="open", index=True
    )
    admin_response = db.Column(db.Text, nullable=True)
    responded_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_feedback_responded_by_id", ondelete="SET NULL"),
        nullable=True,
    )
    responded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    complaint = db.relationship("Complaint", back_populates="feedbacks")
    municipality = db.relationship("Municipality")
    department = db.relationship("Department")
    citizen = db.relationship("User", foreign_keys=[citizen_id])
    responded_by = db.relationship("User", foreign_keys=[responded_by_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "tracking_code": self.complaint.tracking_code if self.complaint else None,
            "municipality_id": self.municipality_id,
            "municipality_name": self.municipality.name if self.municipality else None,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "citizen_id": self.citizen_id,
            "citizen_name": self.citizen.full_name if self.citizen else None,
            "category": self.category or "complaint_resolution",
            "rating": self.rating,
            "is_resolved_confirmed": bool(self.is_resolved_confirmed),
            "comment": self.comment,
            "status": self.status or "open",
            "admin_response": self.admin_response,
            "responded_by_user_id": self.responded_by_user_id,
            "responded_by_name": self.responded_by.full_name if self.responded_by else None,
            "responded_at": self.responded_at.isoformat() if self.responded_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
