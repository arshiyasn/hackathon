"""Admin-managed civic complaint Category model."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True, index=True)
    description = db.Column(db.String(500), nullable=True)
    upload_guidelines = db.Column(db.String(600), nullable=True)
    sla_hours = db.Column(db.Integer, nullable=False, default=48)
    default_department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", name="fk_categories_default_dept_id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    default_department = db.relationship("Department")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "upload_guidelines": self.upload_guidelines,
            "sla_hours": int(self.sla_hours or 48),
            "default_department_id": self.default_department_id,
            "default_department_name": (
                self.default_department.name if self.default_department else None
            ),
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
