"""Department SQLAlchemy model scoped to municipalities."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_departments_municipality_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(120), nullable=False, index=True)
    description = db.Column(db.String(500), nullable=True)
    contact_email = db.Column(db.String(160), nullable=True)
    contact_phone = db.Column(db.String(30), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    municipality = db.relationship("Municipality")
    users = db.relationship("User", back_populates="department", lazy="dynamic")
    complaints = db.relationship("Complaint", back_populates="department", lazy="dynamic")

    def to_dict(self, include_stats: bool = False) -> dict:
        data = {
            "id": self.id,
            "municipality_id": self.municipality_id,
            "municipality_name": self.municipality.name if self.municipality else None,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_stats:
            total = self.complaints.count()
            resolved = self.complaints.filter_by(status="resolved").count()
            rejected = self.complaints.filter_by(status="rejected").count()
            withdrawn = self.complaints.filter_by(status="withdrawn").count()
            staff_count = self.users.filter_by(role="officer").count()
            active_staff_count = self.users.filter_by(role="officer", is_active=True).count()
            available_staff_count = self.users.filter_by(
                role="officer", is_active=True, is_available=True
            ).count()
            data["total_complaints"] = total
            data["resolved_complaints"] = resolved
            data["rejected_complaints"] = rejected
            data["withdrawn_complaints"] = withdrawn
            data["active_complaints"] = total - resolved - rejected - withdrawn
            data["staff_count"] = staff_count
            data["active_staff_count"] = active_staff_count
            data["available_staff_count"] = available_staff_count
        return data
