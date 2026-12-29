"""ComplaintAssignment model tracking department and officer assignment audit history."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ComplaintAssignment(db.Model):
    __tablename__ = "complaint_assignments"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_assignments_complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", name="fk_assignments_department_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    officer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_assignments_officer_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_assignments_assigned_by_id", ondelete="SET NULL"),
        nullable=True,
    )
    note = db.Column(db.String(500), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    assigned_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    complaint = db.relationship("Complaint", back_populates="assignments")
    department = db.relationship("Department")
    officer = db.relationship("User", foreign_keys=[officer_id])
    assigned_by = db.relationship("User", foreign_keys=[assigned_by_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "officer_id": self.officer_id,
            "officer_name": self.officer.full_name if self.officer else None,
            "assigned_by_user_id": self.assigned_by_user_id,
            "assigned_by_name": self.assigned_by.full_name if self.assigned_by else "System",
            "note": self.note,
            "is_active": self.is_active,
            "assigned_at": self.assigned_at.isoformat() if self.assigned_at else None,
        }
