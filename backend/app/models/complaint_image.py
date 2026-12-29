"""ComplaintImage model for multiple evidence and resolution photographs per complaint."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ComplaintImage(db.Model):
    __tablename__ = "complaint_images"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", name="fk_complaint_images_complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    image_type = db.Column(db.String(20), nullable=False, default="evidence", index=True)
    stored_filename = db.Column(db.String(255), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=True)
    mime_type = db.Column(db.String(80), nullable=True)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)
    sha256_hash = db.Column(db.String(64), nullable=True, index=True)
    category_snapshot = db.Column(db.String(80), nullable=True)
    uploaded_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_complaint_images_uploader_id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    complaint = db.relationship("Complaint", back_populates="images")
    uploaded_by = db.relationship("User")

    @property
    def url(self) -> str:
        return f"/uploads/complaints/{self.stored_filename}"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "image_type": self.image_type,
            "stored_filename": self.stored_filename,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "sha256_hash": self.sha256_hash,
            "category_snapshot": self.category_snapshot,
            "url": self.url,
            "uploaded_by_user_id": self.uploaded_by_user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
