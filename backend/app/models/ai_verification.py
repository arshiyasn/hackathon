"""AI Verification history SQLAlchemy model."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AIVerification(db.Model):
    __tablename__ = "ai_verifications"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    engine_mode = db.Column(db.String(64), nullable=False, default="hybrid")
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    confidence_score = db.Column(db.Float, nullable=False, default=0.0)
    detected_category = db.Column(db.String(80), nullable=True)
    nlp_predicted_category = db.Column(db.String(80), nullable=True)
    nlp_confidence = db.Column(db.Float, nullable=True)
    clip_predicted_category = db.Column(db.String(80), nullable=True)
    clip_confidence = db.Column(db.Float, nullable=True)
    text_image_match = db.Column(db.Boolean, nullable=False, default=False)
    is_duplicate = db.Column(db.Boolean, nullable=False, default=False)
    duplicate_of_complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="SET NULL"),
        nullable=True,
    )
    duplicate_score = db.Column(db.Float, nullable=True)
    image_quality_score = db.Column(db.Float, nullable=True)
    suggested_priority = db.Column(db.String(20), nullable=True)
    analysis_details = db.Column(db.JSON, nullable=True)
    verified_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    complaint = db.relationship(
        "Complaint",
        back_populates="verifications",
        foreign_keys=[complaint_id],
    )
    duplicate_of = db.relationship(
        "Complaint",
        foreign_keys=[duplicate_of_complaint_id],
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "engine_mode": self.engine_mode,
            "is_verified": self.is_verified,
            "confidence_score": round(float(self.confidence_score), 4),
            "confidence_percent": round(float(self.confidence_score) * 100),
            "detected_category": self.detected_category,
            "nlp_predicted_category": self.nlp_predicted_category,
            "nlp_confidence": (
                round(float(self.nlp_confidence), 4)
                if self.nlp_confidence is not None
                else None
            ),
            "clip_predicted_category": self.clip_predicted_category,
            "clip_confidence": (
                round(float(self.clip_confidence), 4)
                if self.clip_confidence is not None
                else None
            ),
            "text_image_match": self.text_image_match,
            "is_duplicate": self.is_duplicate,
            "duplicate_of_complaint_id": self.duplicate_of_complaint_id,
            "duplicate_of_tracking_code": (
                self.duplicate_of.tracking_code if self.duplicate_of else None
            ),
            "duplicate_score": (
                round(float(self.duplicate_score), 4)
                if self.duplicate_score is not None
                else None
            ),
            "image_quality_score": (
                round(float(self.image_quality_score), 4)
                if self.image_quality_score is not None
                else None
            ),
            "suggested_priority": self.suggested_priority,
            "analysis_details": self.analysis_details or {},
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
        }
