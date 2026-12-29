"""Municipality and hierarchical RegionWard SQLAlchemy models."""

from datetime import datetime, timezone

from app.extensions import db


MUNICIPALITY_TYPES = (
    "municipality",
    "municipal_corporation",
    "nagar_panchayat",
    "city_council",
    "town_panchayat",
    "local_government",
)

ZONE_TYPES = ("ward", "zone", "locality", "sector", "division")

DEFAULT_HIERARCHY_LABELS = [
    "Country",
    "State/Province",
    "District",
    "City/Municipality",
    "Ward/Zone",
    "Locality/Area",
]

DEFAULT_SLA_CONFIG = {
    "critical": 4,
    "urgent": 4,
    "high": 24,
    "normal": 48,
    "medium": 48,
    "low": 72,
}


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Municipality(db.Model):
    __tablename__ = "municipalities"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(160), nullable=False, unique=True, index=True)
    code = db.Column(db.String(16), nullable=False, unique=True, index=True)
    municipality_type = db.Column(db.String(40), nullable=False, default="municipality")
    country = db.Column(db.String(100), nullable=False, index=True)
    state = db.Column(db.String(120), nullable=False, index=True)
    district = db.Column(db.String(120), nullable=False, index=True)
    city = db.Column(db.String(120), nullable=False, index=True)
    center_lat = db.Column(db.Float, nullable=False)
    center_lng = db.Column(db.Float, nullable=False)
    radius_km = db.Column(db.Float, nullable=False, default=15.0)
    min_lat = db.Column(db.Float, nullable=True)
    max_lat = db.Column(db.Float, nullable=True)
    min_lng = db.Column(db.Float, nullable=True)
    max_lng = db.Column(db.Float, nullable=True)
    boundary_geojson = db.Column(db.JSON, nullable=True)
    hierarchy_labels = db.Column(db.JSON, nullable=True)
    sla_config = db.Column(db.JSON, nullable=True)
    postal_codes = db.Column(db.JSON, nullable=True)
    contact_email = db.Column(db.String(160), nullable=True)
    contact_phone = db.Column(db.String(30), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    wards = db.relationship(
        "RegionWard",
        back_populates="municipality",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def get_sla_hours(self, priority: str | None) -> int:
        cfg = dict(DEFAULT_SLA_CONFIG)
        if isinstance(self.sla_config, dict):
            for k, v in self.sla_config.items():
                try:
                    if int(v) > 0:
                        cfg[k.lower()] = int(v)
                except (TypeError, ValueError):
                    continue
        key = (priority or "normal").lower()
        return int(cfg.get(key, cfg.get("normal", 48)))

    def to_dict(self, include_wards: bool = False, include_stats: bool = False) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "code": self.code,
            "municipality_type": self.municipality_type,
            "country": self.country,
            "state": self.state,
            "district": self.district,
            "city": self.city,
            "center_lat": float(self.center_lat),
            "center_lng": float(self.center_lng),
            "radius_km": float(self.radius_km or 15.0),
            "min_lat": float(self.min_lat) if self.min_lat is not None else None,
            "max_lat": float(self.max_lat) if self.max_lat is not None else None,
            "min_lng": float(self.min_lng) if self.min_lng is not None else None,
            "max_lng": float(self.max_lng) if self.max_lng is not None else None,
            "boundary_geojson": self.boundary_geojson,
            "hierarchy_labels": self.hierarchy_labels or list(DEFAULT_HIERARCHY_LABELS),
            "sla_config": {**DEFAULT_SLA_CONFIG, **(self.sla_config or {})},
            "postal_codes": self.postal_codes or [],
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_wards:
            ward_rows = (
                self.wards.filter_by(is_active=True)
                .order_by(RegionWard.name.asc())
                .all()
            )
            data["wards"] = [w.to_dict() for w in ward_rows]
        if include_stats:
            from app.models.complaint import Complaint
            from app.models.department import Department
            from app.models.user import User

            data["stats"] = {
                "total_complaints": Complaint.query.filter_by(municipality_id=self.id).count(),
                "total_departments": Department.query.filter_by(municipality_id=self.id).count(),
                "total_citizens": User.query.filter_by(municipality_id=self.id, role="citizen").count(),
                "total_officers": User.query.filter_by(municipality_id=self.id, role="officer").count(),
                "total_wards": self.wards.filter_by(is_active=True).count(),
            }
        return data


class RegionWard(db.Model):
    __tablename__ = "region_wards"
    __table_args__ = (
        db.UniqueConstraint("municipality_id", "name", name="uq_region_ward_municipality_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    municipality_id = db.Column(
        db.Integer,
        db.ForeignKey("municipalities.id", name="fk_region_wards_municipality_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_ward_id = db.Column(
        db.Integer,
        db.ForeignKey("region_wards.id", name="fk_region_wards_parent_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name = db.Column(db.String(140), nullable=False)
    code = db.Column(db.String(32), nullable=True)
    zone_type = db.Column(db.String(32), nullable=False, default="ward")
    center_lat = db.Column(db.Float, nullable=True)
    center_lng = db.Column(db.Float, nullable=True)
    radius_km = db.Column(db.Float, nullable=True)
    boundary_geojson = db.Column(db.JSON, nullable=True)
    postal_codes = db.Column(db.JSON, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    municipality = db.relationship("Municipality", back_populates="wards")
    parent_ward = db.relationship("RegionWard", remote_side=[id], backref="localities")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "municipality_id": self.municipality_id,
            "parent_ward_id": self.parent_ward_id,
            "parent_ward_name": self.parent_ward.name if self.parent_ward else None,
            "name": self.name,
            "code": self.code,
            "zone_type": self.zone_type,
            "center_lat": float(self.center_lat) if self.center_lat is not None else None,
            "center_lng": float(self.center_lng) if self.center_lng is not None else None,
            "radius_km": float(self.radius_km) if self.radius_km is not None else None,
            "boundary_geojson": self.boundary_geojson,
            "postal_codes": self.postal_codes or [],
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
