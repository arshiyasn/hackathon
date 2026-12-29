"""Key-value PlatformSetting model for admin-configurable settings."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PlatformSetting(db.Model):
    __tablename__ = "platform_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), nullable=False, unique=True, index=True)
    value = db.Column(db.String(500), nullable=False)
    description = db.Column(db.String(300), nullable=True)
    updated_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_platform_settings_user_id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "key": self.key,
            "value": self.value,
            "description": self.description,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
