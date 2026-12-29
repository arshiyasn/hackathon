"""Complaint SQLAlchemy model."""

from datetime import datetime, timezone

from app.extensions import db

COMPLAINT_PRIORITIES = ("low", "normal", "medium", "high", "urgent", "critical")
COMPLAINT_STATUSES = (
    "submitted",
    "ai_verified",
    "pending_review",
    "assigned",
    "in_progress",
    "resolved",
    "rejected",
    "withdrawn",
)


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Complaint(db.Model):
    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)
    tracking_code = db.Column(db.String(32), nullable=False, unique=True, index=True)
    citizen_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_complaints_municipality_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ward_id = db.Column(
        db.Integer,
        db.ForeignKey("region_wards.id", name="fk_complaints_ward_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    country = db.Column(db.String(100), nullable=True)
    state = db.Column(db.String(120), nullable=True)
    district = db.Column(db.String(120), nullable=True)
    city = db.Column(db.String(120), nullable=True)
    locality = db.Column(db.String(140), nullable=True)
    postal_code = db.Column(db.String(30), nullable=True)
    assigned_officer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    category = db.Column(db.String(80), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255), nullable=True)
    image_phash = db.Column(db.String(64), nullable=True, index=True)
    latitude = db.Column(db.Numeric(10, 7), nullable=False)
    longitude = db.Column(db.Numeric(10, 7), nullable=False)
    address_label = db.Column(db.String(255), nullable=True)
    ward = db.Column(db.String(120), nullable=True, index=True)
    priority = db.Column(
        db.Enum(*COMPLAINT_PRIORITIES, name="complaint_priorities", native_enum=False),
        nullable=False,
        default="medium",
        index=True,
    )
    status = db.Column(
        db.Enum(*COMPLAINT_STATUSES, name="complaint_statuses", native_enum=False),
        nullable=False,
        default="submitted",
        index=True,
    )
    inspection_notes = db.Column(db.Text, nullable=True)
    resolution_notes = db.Column(db.Text, nullable=True)
    resolution_image_path = db.Column(db.String(255), nullable=True)
    resolution_verified_by_citizen = db.Column(db.Boolean, nullable=True)
    withdrawal_reason = db.Column(db.Text, nullable=True)
    withdrawn_at = db.Column(db.DateTime, nullable=True)
    sla_deadline_at = db.Column(db.DateTime, nullable=True, index=True)
    is_escalated = db.Column(db.Boolean, nullable=False, default=False, index=True)
    escalated_at = db.Column(db.DateTime, nullable=True)
    escalation_level = db.Column(db.Integer, nullable=False, default=0)
    escalation_reason = db.Column(db.String(500), nullable=True)
    priority_override_reason = db.Column(db.String(500), nullable=True)
    priority_overridden_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_complaints_priority_overridden_by", ondelete="SET NULL"),
        nullable=True,
    )
    citizen_priority = db.Column(db.String(24), nullable=True)
    ai_recommended_priority = db.Column(db.String(24), nullable=True)
    final_priority_approved = db.Column(db.Boolean, nullable=False, default=False, server_default="0")
    priority_approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_complaints_priority_approved_by", ondelete="SET NULL"),
        nullable=True,
    )
    priority_approved_at = db.Column(db.DateTime, nullable=True)
    location_validated = db.Column(db.Boolean, nullable=False, default=True, server_default="1")
    location_validation_method = db.Column(db.String(40), nullable=True)
    first_response_at = db.Column(db.DateTime, nullable=True)
    assigned_at = db.Column(db.DateTime, nullable=True, index=True)
    acknowledged_at = db.Column(db.DateTime, nullable=True, index=True)
    acknowledged_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_complaints_acknowledged_by", ondelete="SET NULL"),
        nullable=True,
    )
    work_started_at = db.Column(db.DateTime, nullable=True)
    sla_status = db.Column(db.String(40), nullable=False, default="on_track", server_default="on_track", index=True)
    delay_reason = db.Column(db.Text, nullable=True)
    ack_reminder_sent_at = db.Column(db.DateTime, nullable=True)
    ack_escalated_at = db.Column(db.DateTime, nullable=True)
    approaching_alert_sent_at = db.Column(db.DateTime, nullable=True)
    breach_alert_sent_at = db.Column(db.DateTime, nullable=True)
    last_reminder_sent_at = db.Column(db.DateTime, nullable=True)
    expected_resolution_at = db.Column(db.DateTime, nullable=True)
    queue_score = db.Column(db.Float, nullable=False, default=0.0, server_default="0")
    reassignment_requested = db.Column(db.Boolean, nullable=False, default=False, server_default="0")
    reassignment_request_reason = db.Column(db.String(500), nullable=True)
    reopened_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)

    citizen = db.relationship("User", back_populates="complaints", foreign_keys=[citizen_id])
    assigned_officer = db.relationship("User", foreign_keys=[assigned_officer_id])
    priority_overridden_by = db.relationship("User", foreign_keys=[priority_overridden_by_id])
    priority_approved_by = db.relationship("User", foreign_keys=[priority_approved_by_id])
    acknowledged_by = db.relationship("User", foreign_keys=[acknowledged_by_id])
    department = db.relationship("Department", back_populates="complaints")
    municipality = db.relationship("Municipality")
    region_ward = db.relationship("RegionWard")
    priority_history = db.relationship(
        "PriorityHistory",
        back_populates="complaint",
        order_by="desc(PriorityHistory.created_at)",
        cascade="all, delete-orphan",
    )
    verifications = db.relationship(
        "AIVerification",
        back_populates="complaint",
        foreign_keys="AIVerification.complaint_id",
        order_by="desc(AIVerification.verified_at)",
        cascade="all, delete-orphan",
    )
    status_history = db.relationship(
        "ComplaintStatusHistory",
        back_populates="complaint",
        order_by="asc(ComplaintStatusHistory.created_at)",
        cascade="all, delete-orphan",
    )
    images = db.relationship(
        "ComplaintImage",
        back_populates="complaint",
        order_by="asc(ComplaintImage.created_at)",
        cascade="all, delete-orphan",
    )
    assignments = db.relationship(
        "ComplaintAssignment",
        back_populates="complaint",
        order_by="desc(ComplaintAssignment.assigned_at)",
        cascade="all, delete-orphan",
    )
    feedbacks = db.relationship(
        "Feedback",
        back_populates="complaint",
        order_by="desc(Feedback.created_at)",
        cascade="all, delete-orphan",
    )
    supports = db.relationship(
        "ComplaintSupport",
        back_populates="complaint",
        cascade="all, delete-orphan",
    )
    escalations = db.relationship(
        "ComplaintEscalation",
        back_populates="complaint",
        order_by="desc(ComplaintEscalation.created_at)",
        cascade="all, delete-orphan",
    )

    def compute_sla_metrics(self, now: datetime | None = None) -> dict:
        ts = now or utcnow()
        terminal = self.status in ("resolved", "rejected", "withdrawn")
        created = self.created_at or ts
        elapsed_hours = max(0.0, (ts - created).total_seconds() / 3600.0)
        assign_base = self.assigned_at or (self.created_at if self.assigned_officer_id else None)
        unack_hours = (
            max(0.0, (ts - assign_base).total_seconds() / 3600.0)
            if (assign_base and not self.acknowledged_at and not terminal)
            else 0.0
        )
        deadline = self.sla_deadline_at or self.expected_resolution_at
        remaining_seconds = 0 if terminal else (int((deadline - ts).total_seconds()) if deadline else None)
        is_overdue = bool(not terminal and deadline and ts > deadline)
        is_breached = bool(not terminal and (elapsed_hours >= 72.0 or self.sla_status == "breached"))
        is_approaching = bool(
            not terminal
            and not is_breached
            and (elapsed_hours >= 48.0 or (is_overdue and elapsed_hours < 72.0) or self.sla_status == "approaching_breach")
        )
        is_unack_24h = bool(not terminal and self.assigned_officer_id and not self.acknowledged_at and unack_hours >= 24.0)
        is_awaiting_ack = bool(not terminal and self.assigned_officer_id and not self.acknowledged_at)
        resolved_within_2_days = bool(
            self.status == "resolved"
            and self.resolved_at
            and (self.resolved_at - created).total_seconds() <= 48.0 * 3600.0
        )

        if self.status == "resolved":
            if self.resolved_at and (self.resolved_at - created).total_seconds() <= 72.0 * 3600.0:
                stage = "resolved_on_time"
            else:
                stage = "resolved_late"
        elif terminal:
            stage = self.status
        elif is_breached:
            stage = "breached"
        elif is_approaching:
            stage = "approaching_breach"
        elif is_unack_24h:
            stage = "unacknowledged"
        elif is_awaiting_ack and unack_hours >= 12.0:
            stage = "ack_reminder_due"
        elif is_awaiting_ack:
            stage = "awaiting_acknowledgement"
        else:
            stage = "on_track"

        return {
            "sla_stage": stage,
            "remaining_seconds": remaining_seconds,
            "is_overdue": is_overdue or is_breached,
            "is_breached": is_breached,
            "is_approaching_breach": is_approaching,
            "is_awaiting_acknowledgement": is_awaiting_ack,
            "is_unacknowledged_24h": is_unack_24h,
            "elapsed_hours": round(elapsed_hours, 1),
            "unacknowledged_hours": round(unack_hours, 1),
            "resolved_within_2_days": resolved_within_2_days,
        }

    @property
    def is_overdue(self) -> bool:
        if self.status in ("resolved", "rejected", "withdrawn"):
            return False
        now = utcnow()
        if self.sla_deadline_at and now > self.sla_deadline_at:
            return True
        if self.created_at and (now - self.created_at).total_seconds() >= 72.0 * 3600.0:
            return True
        return False

    @property
    def sla_remaining_seconds(self) -> int | None:
        if not self.sla_deadline_at:
            return None
        if self.status in ("resolved", "rejected", "withdrawn"):
            return 0
        return int((self.sla_deadline_at - utcnow()).total_seconds())

    @property
    def latest_verification(self):
        return self.verifications[0] if self.verifications else None

    @property
    def image_url(self) -> str | None:
        if not self.image_path:
            return None
        if self.image_path.startswith(("http://", "https://", "/")):
            return self.image_path
        return f"/uploads/complaints/{self.image_path}"

    @property
    def resolution_image_url(self) -> str | None:
        if not self.resolution_image_path:
            return None
        if self.resolution_image_path.startswith(("http://", "https://", "/")):
            return self.resolution_image_path
        return f"/uploads/complaints/{self.resolution_image_path}"

    def to_dict(self, include_details: bool = False) -> dict:
        latest = self.latest_verification
        evidence_imgs = [img.to_dict() for img in self.images if img.image_type == "evidence"]
        resolution_imgs = [img.to_dict() for img in self.images if img.image_type == "resolution"]
        primary_img_url = evidence_imgs[0]["url"] if evidence_imgs else self.image_url
        primary_res_url = resolution_imgs[-1]["url"] if resolution_imgs else self.resolution_image_url
        latest_feedback = self.feedbacks[0].to_dict() if self.feedbacks else None
        sla = self.compute_sla_metrics()

        data = {
            "id": self.id,
            "tracking_code": self.tracking_code,
            "citizen_id": self.citizen_id,
            "citizen_name": self.citizen.full_name if self.citizen else None,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "municipality_id": self.municipality_id,
            "municipality_name": self.municipality.name if self.municipality else None,
            "municipality_code": self.municipality.code if self.municipality else None,
            "ward_id": self.ward_id,
            "country": self.country or (self.municipality.country if self.municipality else None),
            "state": self.state or (self.municipality.state if self.municipality else None),
            "district": self.district or (self.municipality.district if self.municipality else None),
            "city": self.city or (self.municipality.city if self.municipality else None),
            "locality": self.locality,
            "postal_code": self.postal_code,
            "assigned_officer_id": self.assigned_officer_id,
            "assigned_officer_name": (
                self.assigned_officer.full_name if self.assigned_officer else None
            ),
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "image_path": self.image_path,
            "image_url": primary_img_url,
            "images": evidence_imgs,
            "resolution_images": resolution_imgs,
            "latitude": float(self.latitude),
            "longitude": float(self.longitude),
            "address_label": self.address_label,
            "ward": self.ward,
            "priority": self.priority,
            "citizen_priority": self.citizen_priority,
            "ai_recommended_priority": self.ai_recommended_priority or (latest.suggested_priority if latest else None),
            "final_priority_approved": bool(self.final_priority_approved),
            "priority_approved_by_name": self.priority_approved_by.full_name if self.priority_approved_by else None,
            "priority_approved_at": self.priority_approved_at.isoformat() if self.priority_approved_at else None,
            "location_validated": bool(self.location_validated),
            "location_validation_method": self.location_validation_method,
            "first_response_at": self.first_response_at.isoformat() if self.first_response_at else None,
            "assigned_at": self.assigned_at.isoformat() if self.assigned_at else None,
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            "acknowledged_by_id": self.acknowledged_by_id,
            "acknowledged_by_name": self.acknowledged_by.full_name if self.acknowledged_by else None,
            "work_started_at": self.work_started_at.isoformat() if self.work_started_at else None,
            "delay_reason": self.delay_reason,
            "last_reminder_sent_at": self.last_reminder_sent_at.isoformat() if self.last_reminder_sent_at else None,
            "expected_resolution_at": (
                self.expected_resolution_at.isoformat()
                if self.expected_resolution_at
                else (self.sla_deadline_at.isoformat() if self.sla_deadline_at else None)
            ),
            "queue_score": round(float(self.queue_score or 0.0), 2),
            "reassignment_requested": bool(self.reassignment_requested),
            "reassignment_request_reason": self.reassignment_request_reason,
            "status": self.status,
            "inspection_notes": self.inspection_notes,
            "resolution_notes": self.resolution_notes,
            "resolution_image_path": self.resolution_image_path,
            "resolution_image_url": primary_res_url,
            "resolution_verified_by_citizen": self.resolution_verified_by_citizen,
            "requires_citizen_confirmation": (
                self.status == "resolved" and self.resolution_verified_by_citizen is not True
            ),
            "withdrawal_reason": self.withdrawal_reason,
            "withdrawn_at": self.withdrawn_at.isoformat() if self.withdrawn_at else None,
            "sla_deadline_at": self.sla_deadline_at.isoformat() if self.sla_deadline_at else None,
            "sla_status": sla["sla_stage"],
            "sla_stage": sla["sla_stage"],
            "is_overdue": sla["is_overdue"],
            "is_sla_breached": sla["is_breached"],
            "is_approaching_breach": sla["is_approaching_breach"],
            "is_awaiting_acknowledgement": sla["is_awaiting_acknowledgement"],
            "is_unacknowledged": sla["is_unacknowledged_24h"],
            "resolved_within_2_days": sla["resolved_within_2_days"],
            "elapsed_hours": sla["elapsed_hours"],
            "unacknowledged_hours": sla["unacknowledged_hours"],
            "sla_remaining_seconds": sla["remaining_seconds"],
            "is_escalated": bool(self.is_escalated),
            "escalated_at": self.escalated_at.isoformat() if self.escalated_at else None,
            "escalation_level": int(self.escalation_level or 0),
            "escalation_reason": self.escalation_reason,
            "priority_override_reason": self.priority_override_reason,
            "reopened_count": int(self.reopened_count or 0),
            "support_count": len(self.supports),
            "feedback": latest_feedback,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "ai_verification": latest.to_dict() if latest else None,
        }
        if include_details:
            data["verification_history"] = [v.to_dict() for v in self.verifications]
            data["status_history"] = [h.to_dict() for h in self.status_history]
            data["assignments"] = [a.to_dict() for a in self.assignments]
            data["escalations"] = [e.to_dict() for e in self.escalations]
            data["priority_history"] = [ph.to_dict() for ph in self.priority_history]
        return data

    def to_geojson_feature(self, include_staff_details: bool = True) -> dict:
        latest = self.latest_verification
        evidence_imgs = [img.to_dict() for img in self.images if img.image_type == "evidence"]
        primary_img_url = evidence_imgs[0]["url"] if evidence_imgs else self.image_url
        props = {
            "id": self.id,
            "tracking_code": self.tracking_code,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "status": self.status,
            "priority": self.priority,
            "address_label": self.address_label,
            "ward": self.ward,
            "municipality_id": self.municipality_id,
            "municipality_name": self.municipality.name if self.municipality else None,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "image_url": primary_img_url,
            "images": evidence_imgs,
            "is_verified": bool(latest.is_verified) if latest else False,
            "confidence_score": round(latest.confidence_score, 4) if latest else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "sla_deadline_at": self.sla_deadline_at.isoformat() if self.sla_deadline_at else None,
            "is_overdue": self.is_overdue,
            "is_escalated": bool(self.is_escalated),
            "support_count": len(self.supports),
            "withdrawal_reason": self.withdrawal_reason,
        }
        if include_staff_details:
            props["assigned_officer_id"] = self.assigned_officer_id
            props["assigned_officer_name"] = (
                self.assigned_officer.full_name if self.assigned_officer else None
            )
            props["resolution_image_url"] = self.resolution_image_url
        return {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(self.longitude), float(self.latitude)],
            },
            "properties": props,
        }
