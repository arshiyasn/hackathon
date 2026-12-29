"""Administrator region permissions and citizen region change request models."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AdminRegionPermission(db.Model):
    __tablename__ = "admin_region_permissions"
    __table_args__ = (
        db.UniqueConstraint(
            "admin_user_id",
            "municipality_id",
            "ward_id",
            name="uq_admin_region_perm",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    admin_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_admin_region_perm_admin_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_admin_region_perm_municipality_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ward_id = db.Column(
        db.Integer,
        db.ForeignKey("region_wards.id", name="fk_admin_region_perm_ward_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    permission_level = db.Column(db.String(32), nullable=False, default="full")
    assigned_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_admin_region_perm_assigner_id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    admin_user = db.relationship("User", foreign_keys=[admin_user_id])
    municipality = db.relationship("Municipality")
    ward = db.relationship("RegionWard")
    assigned_by = db.relationship("User", foreign_keys=[assigned_by_user_id])

    def to_dict(self) -> dict:
        m = self.municipality
        return {
            "id": self.id,
            "admin_user_id": self.admin_user_id,
            "admin_name": self.admin_user.full_name if self.admin_user else None,
            "admin_email": self.admin_user.email if self.admin_user else None,
            "municipality_id": self.municipality_id,
            "municipality_name": m.name if m else None,
            "municipality_code": m.code if m else None,
            "country": m.country if m else None,
            "state": m.state if m else None,
            "district": m.district if m else None,
            "city": m.city if m else None,
            "ward_id": self.ward_id,
            "ward_name": self.ward.name if self.ward else "All Wards/Zones",
            "permission_level": self.permission_level,
            "assigned_by_user_id": self.assigned_by_user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RegionChangeRequest(db.Model):
    __tablename__ = "region_change_requests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_region_change_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    old_municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_region_change_old_muni_id", ondelete="SET NULL"),
        nullable=True,
    )
    old_ward_id = db.Column(
        db.Integer,
        db.ForeignKey("region_wards.id", name="fk_region_change_old_ward_id", ondelete="SET NULL"),
        nullable=True,
    )
    old_country = db.Column(db.String(100), nullable=True)
    old_state = db.Column(db.String(120), nullable=True)
    old_district = db.Column(db.String(120), nullable=True)
    old_city = db.Column(db.String(120), nullable=True)
    old_ward_name = db.Column(db.String(140), nullable=True)
    old_address = db.Column(db.String(300), nullable=True)
    old_postal_code = db.Column(db.String(30), nullable=True)

    new_municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_region_change_new_muni_id", ondelete="SET NULL"),
        nullable=False,
        index=True,
    )
    new_ward_id = db.Column(
        db.Integer,
        db.ForeignKey("region_wards.id", name="fk_region_change_new_ward_id", ondelete="SET NULL"),
        nullable=True,
    )
    new_country = db.Column(db.String(100), nullable=False)
    new_state = db.Column(db.String(120), nullable=False)
    new_district = db.Column(db.String(120), nullable=False)
    new_city = db.Column(db.String(120), nullable=False)
    new_ward_name = db.Column(db.String(140), nullable=True)
    new_locality = db.Column(db.String(140), nullable=True)
    new_address = db.Column(db.String(300), nullable=False)
    new_postal_code = db.Column(db.String(30), nullable=False)
    new_latitude = db.Column(db.Float, nullable=True)
    new_longitude = db.Column(db.Float, nullable=True)

    reason = db.Column(db.Text, nullable=False)
    verification_note = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    reviewed_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_region_change_reviewer_id", ondelete="SET NULL"),
        nullable=True,
    )
    review_note = db.Column(db.Text, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", foreign_keys=[user_id])
    old_municipality = db.relationship("Municipality", foreign_keys=[old_municipality_id])
    new_municipality = db.relationship("Municipality", foreign_keys=[new_municipality_id])
    new_ward = db.relationship("RegionWard", foreign_keys=[new_ward_id])
    reviewed_by = db.relationship("User", foreign_keys=[reviewed_by_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_name": self.user.full_name if self.user else None,
            "user_email": self.user.email if self.user else None,
            "old_municipality_id": self.old_municipality_id,
            "old_municipality_name": self.old_municipality.name if self.old_municipality else None,
            "old_region_summary": ", ".join(
                x for x in [self.old_ward_name, self.old_city, self.old_district, self.old_state, self.old_country] if x
            ),
            "old_address": self.old_address,
            "old_postal_code": self.old_postal_code,
            "new_municipality_id": self.new_municipality_id,
            "new_municipality_name": self.new_municipality.name if self.new_municipality else None,
            "new_ward_id": self.new_ward_id,
            "new_ward_name": self.new_ward_name or (self.new_ward.name if self.new_ward else None),
            "new_country": self.new_country,
            "new_state": self.new_state,
            "new_district": self.new_district,
            "new_city": self.new_city,
            "new_locality": self.new_locality,
            "new_address": self.new_address,
            "new_postal_code": self.new_postal_code,
            "new_latitude": self.new_latitude,
            "new_longitude": self.new_longitude,
            "new_region_summary": ", ".join(
                x for x in [self.new_ward_name, self.new_city, self.new_district, self.new_state, self.new_country] if x
            ),
            "reason": self.reason,
            "verification_note": self.verification_note,
            "status": self.status,
            "reviewed_by_user_id": self.reviewed_by_user_id,
            "reviewed_by_name": self.reviewed_by.full_name if self.reviewed_by else None,
            "review_note": self.review_note,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
