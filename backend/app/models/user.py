"""User SQLAlchemy model with multi-region home jurisdiction and officer availability."""

from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

USER_ROLES = ("citizen", "officer", "admin", "super_admin")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False, unique=True, index=True)
    phone = db.Column(db.String(30), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum(*USER_ROLES, name="user_roles", native_enum=False),
        nullable=False,
        default="citizen",
        index=True,
    )
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    designation = db.Column(db.String(120), nullable=True)

    # Multi-region home / service jurisdiction fields
    municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_users_municipality_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ward_id = db.Column(
        db.Integer,
        db.ForeignKey("region_wards.id", name="fk_users_ward_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    country = db.Column(db.String(100), nullable=True)
    state = db.Column(db.String(120), nullable=True)
    district = db.Column(db.String(120), nullable=True)
    city = db.Column(db.String(120), nullable=True)
    ward_name = db.Column(db.String(140), nullable=True)
    locality = db.Column(db.String(140), nullable=True)
    residential_address = db.Column(db.String(300), nullable=True)
    postal_code = db.Column(db.String(30), nullable=True)
    home_latitude = db.Column(db.Float, nullable=True)
    home_longitude = db.Column(db.Float, nullable=True)
    region_verified = db.Column(db.Boolean, nullable=False, default=False, server_default="0")
    region_verified_at = db.Column(db.DateTime, nullable=True)

    # Officer availability flag for fair automatic assignment
    is_available = db.Column(db.Boolean, nullable=False, default=True, server_default="1")

    # Security fields
    must_change_password = db.Column(
        db.Boolean, nullable=False, default=False, server_default="0"
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    locked_until = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    department = db.relationship("Department", back_populates="users")
    municipality = db.relationship("Municipality", foreign_keys=[municipality_id])
    ward = db.relationship("RegionWard", foreign_keys=[ward_id])
    region_permissions = db.relationship(
        "AdminRegionPermission",
        foreign_keys="AdminRegionPermission.admin_user_id",
        back_populates="admin_user",
        cascade="all, delete-orphan",
    )
    complaints = db.relationship(
        "Complaint",
        back_populates="citizen",
        foreign_keys="Complaint.citizen_id",
        lazy="dynamic",
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def region_summary(self) -> str:
        parts = [
            self.ward_name or (self.ward.name if self.ward else None),
            self.city or (self.municipality.city if self.municipality else None),
            self.district or (self.municipality.district if self.municipality else None),
            self.state or (self.municipality.state if self.municipality else None),
            self.country or (self.municipality.country if self.municipality else None),
        ]
        return ", ".join(p for p in parts if p)

    def to_dict(self, include_regions: bool = False) -> dict:
        m = self.municipality
        data = {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "designation": self.designation,
            "municipality_id": self.municipality_id,
            "municipality_name": m.name if m else None,
            "municipality_code": m.code if m else None,
            "ward_id": self.ward_id,
            "ward_name": self.ward_name or (self.ward.name if self.ward else None),
            "locality": self.locality,
            "country": self.country or (m.country if m else None),
            "state": self.state or (m.state if m else None),
            "district": self.district or (m.district if m else None),
            "city": self.city or (m.city if m else None),
            "residential_address": self.residential_address,
            "postal_code": self.postal_code,
            "home_latitude": self.home_latitude,
            "home_longitude": self.home_longitude,
            "region_verified": bool(self.region_verified),
            "region_verified_at": (
                self.region_verified_at.isoformat() if self.region_verified_at else None
            ),
            "region_summary": self.region_summary,
            "is_available": bool(self.is_available),
            "must_change_password": bool(self.must_change_password),
            "is_active": bool(self.is_active),
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_regions or self.role == "admin":
            data["authorized_regions"] = [p.to_dict() for p in self.region_permissions]
        return data
