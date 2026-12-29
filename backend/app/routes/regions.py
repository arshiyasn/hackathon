"""Multi-region geography, validation, region change requests, and super-admin routes."""

import re
import secrets
import string
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import func

from app.extensions import db
from app.models import (
    DEFAULT_HIERARCHY_LABELS,
    DEFAULT_SLA_CONFIG,
    MUNICIPALITY_TYPES,
    AdminRegionPermission,
    AuditLog,
    Complaint,
    Department,
    Feedback,
    Municipality,
    PlatformSetting,
    RegionChangeRequest,
    RegionWard,
    User,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification
from app.services.region_service import (
    get_authorized_regions_payload,
    resolve_admin_active_municipality_id,
    validate_citizen_complaint_location,
    verify_citizen_home_region,
)
from app.utils.ap_districts import (
    ANDHRA_PRADESH_DISTRICTS,
    FIXED_COUNTRY,
    FIXED_STATE,
    canonical_ap_district,
)
from app.utils.decorators import get_current_user, role_required
from app.utils.geo import compute_bbox_from_radius, is_valid_coordinates

regions_bp = Blueprint("regions", __name__, url_prefix="/api")
super_admin_bp = Blueprint("super_admin", __name__, url_prefix="/api/super-admin")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")


def _gen_password(length: int = 14) -> str:
    upper, lower, digits, sym = string.ascii_uppercase, string.ascii_lowercase, string.digits, "@#$%&*!"
    chars = [
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(digits),
        secrets.choice(sym),
    ]
    pool = upper + lower + digits + sym
    chars.extend(secrets.choice(pool) for _ in range(max(6, length - 4)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


# ─────────────────────────────────────────────────────────────────────────────
# Public Configurable Geographical Hierarchy (Country → State → District → Municipality → Ward)
# ─────────────────────────────────────────────────────────────────────────────

@regions_bp.get("/regions/hierarchy")
def get_public_region_hierarchy():
    """Return Andhra Pradesh ONLY hierarchy: all 26 official districts and configured AP municipalities."""
    district = (request.args.get("district") or "").strip()
    include_wards = request.args.get("include_wards", "1") in ("1", "true", "yes")

    q = Municipality.query.filter(
        Municipality.is_active.is_(True),
        func.lower(Municipality.state) == FIXED_STATE.lower(),
    )
    if district:
        canonical = canonical_ap_district(district)
        if not canonical:
            return jsonify(
                {
                    "state": FIXED_STATE,
                    "districts": list(ANDHRA_PRADESH_DISTRICTS),
                    "municipalities": [],
                    "error": "Selected district is not a valid Andhra Pradesh district.",
                }
            ), 400
        q = q.filter(func.lower(Municipality.district) == canonical.lower())

    munis = q.order_by(Municipality.district.asc(), Municipality.name.asc()).all()

    return jsonify(
        {
            "state": FIXED_STATE,
            "country": FIXED_COUNTRY,
            "hierarchy_labels": ["District", "Municipality/Municipal Corporation", "Ward/Zone"],
            "districts": list(ANDHRA_PRADESH_DISTRICTS),
            "municipalities": [m.to_dict(include_wards=include_wards) for m in munis],
        }
    )


def _natural_ward_sort_key(ward: RegionWard):
    import re
    parts = re.split(r"(\d+)", ward.name or "")
    return [int(p) if p.isdigit() else p.lower() for p in parts]


@regions_bp.get("/regions/municipalities/<int:municipality_id>/wards")
def list_municipality_wards(municipality_id: int):
    muni = db.session.get(Municipality, municipality_id)
    if not muni or not muni.is_active or (muni.state or "").lower() != FIXED_STATE.lower():
        return jsonify({"error": "Municipality not found in Andhra Pradesh."}), 404
    wards = RegionWard.query.filter_by(municipality_id=muni.id, is_active=True).all()
    wards.sort(key=_natural_ward_sort_key)
    return jsonify({"municipality": muni.to_dict(), "wards": [w.to_dict() for w in wards]})


# ─────────────────────────────────────────────────────────────────────────────
# Citizen Complaint Location Validation & Region Change Requests
# ─────────────────────────────────────────────────────────────────────────────

@regions_bp.post("/regions/validate-location")
@role_required("citizen", "officer", "admin", "super_admin")
def validate_location_for_complaint():
    """Validate whether a detected GPS pin or manual address falls inside citizen's home jurisdiction."""
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        lat = float(body.get("latitude"))
        lng = float(body.get("longitude"))
    except (TypeError, ValueError):
        return jsonify({"allowed": False, "error": "Valid latitude and longitude are required."}), 400

    req_muni_id = body.get("municipality_id")
    if req_muni_id not in (None, ""):
        try:
            req_muni_id = int(req_muni_id)
        except (TypeError, ValueError):
            return jsonify({"allowed": False, "error": "Invalid municipality_id."}), 400
    else:
        req_muni_id = None

    result = validate_citizen_complaint_location(
        citizen=user,
        latitude=lat,
        longitude=lng,
        requested_municipality_id=req_muni_id,
        ward_name=body.get("ward"),
        postal_code=body.get("postal_code"),
        address_label=body.get("address_label"),
        is_manual_fallback=bool(body.get("is_manual_fallback", False)),
    )
    muni = result.get("municipality")
    return jsonify(
        {
            "allowed": bool(result["allowed"]),
            "method": result["method"],
            "distance_km": result["distance_km"],
            "message": result["message"],
            "municipality": muni.to_dict() if muni else None,
        }
    )


@regions_bp.get("/regions/change-requests/my")
@role_required("citizen", "officer", "admin", "super_admin")
def list_my_region_change_requests():
    user = get_current_user()
    rows = (
        RegionChangeRequest.query.filter_by(user_id=user.id)
        .order_by(RegionChangeRequest.created_at.desc())
        .all()
    )
    return jsonify({"requests": [r.to_dict() for r in rows]})


@regions_bp.post("/regions/change-requests")
@role_required("citizen")
def submit_region_change_request():
    """Allow a permanently relocated citizen to request a verified home region change."""
    user = get_current_user()
    body = request.get_json(silent=True) or {}

    new_muni_id = body.get("new_municipality_id")
    if not new_muni_id:
        return jsonify({"error": "Please select the new municipality/city."}), 400
    try:
        new_muni = db.session.get(Municipality, int(new_muni_id))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid new_municipality_id."}), 400
    if not new_muni or not new_muni.is_active or (new_muni.state or "").lower() != FIXED_STATE.lower():
        return jsonify({"error": "Selected municipality is not available in Andhra Pradesh."}), 404

    # Require a valid ward whenever wards are configured; block incomplete requests if wards aren't configured yet
    configured_wards_count = RegionWard.query.filter_by(municipality_id=new_muni.id, is_active=True).count()
    new_ward = None
    if body.get("new_ward_id"):
        try:
            new_ward = db.session.get(RegionWard, int(body.get("new_ward_id")))
        except (TypeError, ValueError):
            new_ward = None
        if not new_ward or new_ward.municipality_id != new_muni.id:
            return jsonify({"error": "Selected ward does not belong to the chosen municipality."}), 400
    elif configured_wards_count > 0:
        return jsonify({"error": f"Please select a ward for {new_muni.name}."}), 400
    else:
        return (
            jsonify(
                {
                    "error": (
                        f"Official ward data is not yet configured for {new_muni.name}. "
                        "An authorized administrator must configure wards before relocation requests can be submitted."
                    )
                }
            ),
            400,
        )

    new_address = (body.get("new_address") or "").strip()
    new_postal_code = (body.get("new_postal_code") or "").strip() or "N/A"
    reason = (body.get("reason") or "").strip()
    if len(new_address) < 5:
        return jsonify({"error": "Please provide your complete new residential address."}), 400
    if len(reason) < 10:
        return jsonify({"error": "Please explain the permanent relocation reason (min 10 characters)."}), 400

    lat, lng = body.get("new_latitude"), body.get("new_longitude")
    lat_f = float(lat) if lat not in (None, "") else None
    lng_f = float(lng) if lng not in (None, "") else None

    verified_ok, verify_msg = verify_citizen_home_region(
        municipality=new_muni,
        postal_code=None if new_postal_code == "N/A" else new_postal_code,
        latitude=lat_f,
        longitude=lng_f,
        ward=new_ward,
    )
    if not verified_ok:
        return jsonify({"error": verify_msg}), 400

    existing_pending = RegionChangeRequest.query.filter_by(user_id=user.id, status="pending").first()
    if existing_pending:
        return jsonify({"error": "You already have a pending region change request awaiting review."}), 409

    req_row = RegionChangeRequest(
        user_id=user.id,
        old_municipality_id=user.municipality_id,
        old_ward_id=user.ward_id,
        old_country=FIXED_COUNTRY,
        old_state=FIXED_STATE,
        old_district=user.district,
        old_city=user.city,
        old_ward_name=user.ward_name,
        old_address=user.residential_address,
        old_postal_code=user.postal_code,
        new_municipality_id=new_muni.id,
        new_ward_id=new_ward.id if new_ward else None,
        new_country=FIXED_COUNTRY,
        new_state=FIXED_STATE,
        new_district=new_muni.district,
        new_city=new_muni.city,
        new_ward_name=(body.get("new_ward_name") or (new_ward.name if new_ward else "")).strip() or None,
        new_locality=(body.get("new_locality") or "").strip() or None,
        new_address=new_address,
        new_postal_code=new_postal_code,
        new_latitude=lat_f if lat_f is not None else new_muni.center_lat,
        new_longitude=lng_f if lng_f is not None else new_muni.center_lng,
        reason=reason,
        verification_note=(body.get("verification_note") or "").strip() or None,
        status="pending",
    )
    db.session.add(req_row)
    record_audit_log(
        action="region_change_requested",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        details={"old_municipality_id": user.municipality_id, "new_municipality_id": new_muni.id},
    )
    # Notify admins of both old & new municipalities + super admins
    target_muni_ids = {x for x in (user.municipality_id, new_muni.id) if x is not None}
    perm_admins = AdminRegionPermission.query.filter(
        AdminRegionPermission.municipality_id.in_(target_muni_ids)
    ).all()
    notified_ids = {p.admin_user_id for p in perm_admins}
    for sa in User.query.filter_by(role="super_admin", is_active=True).all():
        notified_ids.add(sa.id)
    for aid in notified_ids:
        create_notification(
            user_id=aid,
            event_type="region_change",
            title="Region Change Request Pending",
            message=f"{user.full_name} requested relocation to {new_muni.name}.",
        )

    db.session.commit()
    return (
        jsonify(
            {
                "message": "Region change request submitted for authorized administrative verification.",
                "request": req_row.to_dict(),
            }
        ),
        201,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Administrator Authorized Regions & Region Change Review
# ─────────────────────────────────────────────────────────────────────────────

@regions_bp.get("/admin/authorized-regions")
@role_required("admin", "super_admin")
def get_admin_authorized_regions():
    user = get_current_user()
    regions = get_authorized_regions_payload(user)
    return jsonify({"regions": regions, "role": user.role})


@regions_bp.get("/admin/region-change-requests")
@role_required("admin", "super_admin")
def list_admin_region_change_requests():
    user = get_current_user()
    requested_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    status_filter = (request.args.get("status") or "").strip().lower()

    q = RegionChangeRequest.query
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, requested_muni)
        if err:
            return jsonify({"error": err}), 403
        q = q.filter(
            (RegionChangeRequest.new_municipality_id == muni_id)
            | (RegionChangeRequest.old_municipality_id == muni_id)
        )
    elif requested_muni:
        try:
            mid = int(requested_muni)
            q = q.filter(
                (RegionChangeRequest.new_municipality_id == mid)
                | (RegionChangeRequest.old_municipality_id == mid)
            )
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400

    if status_filter in ("pending", "approved", "rejected"):
        q = q.filter(RegionChangeRequest.status == status_filter)

    rows = q.order_by(RegionChangeRequest.created_at.desc()).all()
    return jsonify({"requests": [r.to_dict() for r in rows]})


@regions_bp.patch("/admin/region-change-requests/<int:req_id>")
@role_required("admin", "super_admin")
def review_region_change_request(req_id: int):
    user = get_current_user()
    row = db.session.get(RegionChangeRequest, req_id)
    if not row:
        return jsonify({"error": "Region change request not found."}), 404
    if row.status != "pending":
        return jsonify({"error": f"Request has already been {row.status}."}), 409

    if user.role == "admin":
        allowed = {p.municipality_id for p in AdminRegionPermission.query.filter_by(admin_user_id=user.id).all()}
        if row.new_municipality_id not in allowed and row.old_municipality_id not in allowed:
            return jsonify({"error": "You are not authorized to review this region change request."}), 403

    body = request.get_json(silent=True) or {}
    decision = (body.get("decision") or "").strip().lower()
    review_note = (body.get("review_note") or "").strip() or None
    if decision not in ("approved", "rejected"):
        return jsonify({"error": "Decision must be 'approved' or 'rejected'."}), 400

    now = _utcnow()
    row.status = decision
    row.reviewed_by_user_id = user.id
    row.review_note = review_note
    row.reviewed_at = now

    citizen = db.session.get(User, row.user_id)
    if decision == "approved" and citizen:
        citizen.municipality_id = row.new_municipality_id
        citizen.ward_id = row.new_ward_id
        citizen.country = row.new_country
        citizen.state = row.new_state
        citizen.district = row.new_district
        citizen.city = row.new_city
        citizen.ward_name = row.new_ward_name
        citizen.locality = row.new_locality
        citizen.residential_address = row.new_address
        citizen.postal_code = row.new_postal_code
        citizen.home_latitude = row.new_latitude
        citizen.home_longitude = row.new_longitude
        citizen.region_verified = True
        citizen.region_verified_at = now

    if citizen:
        create_notification(
            user_id=citizen.id,
            event_type="region_change",
            title=f"Region Change {decision.title()}",
            message=(
                f"Your request to relocate to {row.new_municipality.name if row.new_municipality else row.new_city} "
                f"was {decision}." + (f" Note: {review_note}" if review_note else "")
            ),
        )

    record_audit_log(
        action=f"region_change_{decision}",
        entity_type="user",
        entity_id=row.user_id,
        actor_user_id=user.id,
        details={
            "request_id": row.id,
            "old_municipality_id": row.old_municipality_id,
            "new_municipality_id": row.new_municipality_id,
            "review_note": review_note,
        },
    )
    db.session.commit()
    return jsonify({"message": f"Region change request {decision}.", "request": row.to_dict()})


@regions_bp.get("/admin/regional-settings")
@role_required("admin", "super_admin")
def get_regional_settings():
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
    if err:
        return jsonify({"error": err}), 403
    if not muni_id:
        return jsonify({"error": "Select a municipality to view its regional settings."}), 400
    muni = db.session.get(Municipality, muni_id)
    if not muni:
        return jsonify({"error": "Municipality not found."}), 404
    return jsonify({"municipality": muni.to_dict(include_wards=True, include_stats=True)})


@regions_bp.put("/admin/regional-settings")
@role_required("admin", "super_admin")
def update_regional_settings():
    """Allow an authorized municipality admin to configure SLA durations, contact info & wards."""
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    req_muni = body.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
    if err:
        return jsonify({"error": err}), 403
    if not muni_id:
        return jsonify({"error": "Select a municipality first."}), 400
    muni = db.session.get(Municipality, muni_id)
    if not muni:
        return jsonify({"error": "Municipality not found."}), 404

    if "sla_config" in body and isinstance(body["sla_config"], dict):
        cfg = {**DEFAULT_SLA_CONFIG, **(muni.sla_config or {})}
        for k, v in body["sla_config"].items():
            try:
                num = int(v)
                if 1 <= num <= 720:
                    cfg[k.lower()] = num
            except (TypeError, ValueError):
                return jsonify({"error": f"Invalid SLA duration for {k}."}), 400
        muni.sla_config = cfg
    if "contact_email" in body:
        muni.contact_email = (body["contact_email"] or "").strip() or None
    if "contact_phone" in body:
        muni.contact_phone = (body["contact_phone"] or "").strip() or None
    if "hierarchy_labels" in body and isinstance(body["hierarchy_labels"], list) and len(body["hierarchy_labels"]) >= 3:
        muni.hierarchy_labels = [str(x).strip() for x in body["hierarchy_labels"][:8] if str(x).strip()]

    record_audit_log(
        action="regional_settings_updated",
        entity_type="municipality",
        entity_id=muni.code,
        actor_user_id=user.id,
        details={"sla_config": muni.sla_config},
    )
    db.session.commit()
    return jsonify({"message": "Regional settings updated.", "municipality": muni.to_dict(include_wards=True)})


# ─────────────────────────────────────────────────────────────────────────────
# Platform Super-Administrator APIs (Strictly super_admin ONLY)
# ─────────────────────────────────────────────────────────────────────────────

@super_admin_bp.get("/overview")
@role_required("super_admin")
def super_admin_overview():
    munis = Municipality.query.order_by(Municipality.name.asc()).all()
    total_complaints = Complaint.query.count()
    resolved_complaints = Complaint.query.filter_by(status="resolved").count()
    total_citizens = User.query.filter_by(role="citizen").count()
    total_officers = User.query.filter_by(role="officer").count()
    total_admins = User.query.filter_by(role="admin").count()
    pending_relocations = RegionChangeRequest.query.filter_by(status="pending").count()
    total_feedback = Feedback.query.count()
    return jsonify(
        {
            "kpis": {
                "total_municipalities": len(munis),
                "active_municipalities": sum(1 for m in munis if m.is_active),
                "total_complaints": total_complaints,
                "resolved_complaints": resolved_complaints,
                "resolution_rate": round((resolved_complaints / total_complaints) * 100, 1) if total_complaints else 0.0,
                "total_citizens": total_citizens,
                "total_officers": total_officers,
                "total_admins": total_admins,
                "pending_region_changes": pending_relocations,
                "total_feedback": total_feedback,
            },
            "municipalities": [m.to_dict(include_wards=False, include_stats=True) for m in munis],
        }
    )


@super_admin_bp.get("/municipalities")
@role_required("super_admin")
def sa_list_municipalities():
    munis = Municipality.query.order_by(Municipality.name.asc()).all()
    return jsonify({"municipalities": [m.to_dict(include_wards=True, include_stats=True) for m in munis]})


@super_admin_bp.post("/municipalities")
@role_required("super_admin")
def sa_create_municipality():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    code = (body.get("code") or "").strip().upper()
    raw_district = (body.get("district") or "").strip()
    district = canonical_ap_district(raw_district)
    city = (body.get("city") or "").strip()
    if not all([name, code, raw_district, city]):
        return jsonify({"error": "name, code, district, and city are required."}), 400
    if not district:
        return jsonify({"error": "CivicFix AI supports Andhra Pradesh districts only. Select a valid AP district."}), 400
    country = FIXED_COUNTRY
    state = FIXED_STATE
    if len(code) < 2 or len(code) > 12:
        return jsonify({"error": "Municipality code must be 2 to 12 characters."}), 400
    try:
        center_lat = float(body.get("center_lat"))
        center_lng = float(body.get("center_lng"))
        radius_km = float(body.get("radius_km", 15.0))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid center_lat, center_lng, and radius_km are required."}), 400
    if not is_valid_coordinates(center_lat, center_lng) or radius_km <= 0:
        return jsonify({"error": "Invalid boundary coordinates or radius."}), 400

    slug = _slugify(body.get("slug") or f"{city}-{name}")
    if Municipality.query.filter((Municipality.code == code) | (Municipality.slug == slug)).first():
        return jsonify({"error": "Municipality with this code or slug already exists."}), 409

    m_type = (body.get("municipality_type") or "municipality").strip()
    if m_type not in MUNICIPALITY_TYPES:
        m_type = "municipality"

    bbox = compute_bbox_from_radius(center_lat, center_lng, radius_km)
    muni = Municipality(
        name=name,
        slug=slug,
        code=code,
        municipality_type=m_type,
        country=country,
        state=state,
        district=district,
        city=city,
        center_lat=center_lat,
        center_lng=center_lng,
        radius_km=radius_km,
        min_lat=bbox["min_lat"],
        max_lat=bbox["max_lat"],
        min_lng=bbox["min_lng"],
        max_lng=bbox["max_lng"],
        boundary_geojson=body.get("boundary_geojson"),
        hierarchy_labels=body.get("hierarchy_labels") or list(DEFAULT_HIERARCHY_LABELS),
        sla_config={**DEFAULT_SLA_CONFIG, **(body.get("sla_config") or {})},
        postal_codes=[str(p).strip() for p in (body.get("postal_codes") or []) if str(p).strip()],
        contact_email=(body.get("contact_email") or "").strip() or None,
        contact_phone=(body.get("contact_phone") or "").strip() or None,
        is_active=bool(body.get("is_active", True)),
    )
    db.session.add(muni)
    db.session.flush()

    # Optionally seed standard configurable departments immediately on onboarding
    if body.get("seed_default_departments", True):
        default_depts = [
            ("Roads and Potholes", "roads"),
            ("Electricity and Streetlights", "electricity"),
            ("Water Supply", "water-supply"),
            ("Garbage and Sanitation", "sanitation"),
            ("Drainage and Sewage", "drainage"),
            ("Public Infrastructure", "infrastructure"),
            ("Parks and Public Spaces", "parks"),
            ("Other Municipal Services", "other-services"),
        ]
        for dname, dsuffix in default_depts:
            db.session.add(
                Department(
                    municipality_id=muni.id,
                    name=dname,
                    slug=f"{code.lower()}-{dsuffix}",
                    description=f"{dname} division for {muni.name}.",
                    is_active=True,
                )
            )

    record_audit_log(
        action="municipality_created",
        entity_type="municipality",
        entity_id=muni.code,
        actor_user_id=user.id,
        details={"name": muni.name, "city": muni.city, "country": muni.country},
    )
    db.session.commit()
    return jsonify({"message": "Municipality onboarded successfully.", "municipality": muni.to_dict(include_wards=True, include_stats=True)}), 201


@super_admin_bp.put("/municipalities/<int:muni_id>")
@role_required("super_admin")
def sa_update_municipality(muni_id: int):
    user = get_current_user()
    muni = db.session.get(Municipality, muni_id)
    if not muni:
        return jsonify({"error": "Municipality not found."}), 404
    body = request.get_json(silent=True) or {}

    for field in ("name", "country", "state", "district", "city", "municipality_type", "contact_email", "contact_phone"):
        if field in body and body[field] is not None:
            setattr(muni, field, str(body[field]).strip())

    if "center_lat" in body or "center_lng" in body or "radius_km" in body:
        lat = float(body.get("center_lat", muni.center_lat))
        lng = float(body.get("center_lng", muni.center_lng))
        rad = float(body.get("radius_km", muni.radius_km))
        if not is_valid_coordinates(lat, lng) or rad <= 0:
            return jsonify({"error": "Invalid boundary coordinates or radius."}), 400
        muni.center_lat, muni.center_lng, muni.radius_km = lat, lng, rad
        bbox = compute_bbox_from_radius(lat, lng, rad)
        muni.min_lat, muni.max_lat, muni.min_lng, muni.max_lng = (
            bbox["min_lat"], bbox["max_lat"], bbox["min_lng"], bbox["max_lng"]
        )

    if "boundary_geojson" in body:
        muni.boundary_geojson = body["boundary_geojson"]
    if "hierarchy_labels" in body and isinstance(body["hierarchy_labels"], list):
        muni.hierarchy_labels = [str(x).strip() for x in body["hierarchy_labels"] if str(x).strip()]
    if "sla_config" in body and isinstance(body["sla_config"], dict):
        muni.sla_config = {**DEFAULT_SLA_CONFIG, **(muni.sla_config or {}), **body["sla_config"]}
    if "postal_codes" in body and isinstance(body["postal_codes"], list):
        muni.postal_codes = [str(p).strip() for p in body["postal_codes"] if str(p).strip()]
    if "is_active" in body:
        muni.is_active = bool(body["is_active"])

    record_audit_log(
        action="municipality_updated",
        entity_type="municipality",
        entity_id=muni.code,
        actor_user_id=user.id,
        details={"is_active": muni.is_active, "radius_km": muni.radius_km},
    )
    db.session.commit()
    return jsonify({"message": "Municipality updated.", "municipality": muni.to_dict(include_wards=True, include_stats=True)})


@super_admin_bp.post("/municipalities/<int:muni_id>/wards")
@role_required("super_admin")
def sa_create_ward(muni_id: int):
    muni = db.session.get(Municipality, muni_id)
    if not muni:
        return jsonify({"error": "Municipality not found."}), 404
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Ward/zone name is required."}), 400
    if RegionWard.query.filter_by(municipality_id=muni.id, name=name).first():
        return jsonify({"error": "A ward/zone with this name already exists in this municipality."}), 409

    ward = RegionWard(
        municipality_id=muni.id,
        parent_ward_id=body.get("parent_ward_id") or None,
        name=name,
        code=(body.get("code") or "").strip() or None,
        zone_type=(body.get("zone_type") or "ward").strip(),
        center_lat=float(body["center_lat"]) if body.get("center_lat") not in (None, "") else muni.center_lat,
        center_lng=float(body["center_lng"]) if body.get("center_lng") not in (None, "") else muni.center_lng,
        postal_codes=[str(p).strip() for p in (body.get("postal_codes") or muni.postal_codes or []) if str(p).strip()],
        is_active=True,
    )
    db.session.add(ward)
    db.session.commit()
    return jsonify({"message": "Ward/zone added.", "ward": ward.to_dict()}), 201


@super_admin_bp.get("/admins")
@role_required("super_admin")
def sa_list_admins():
    admins = User.query.filter(User.role.in_(("admin", "super_admin"))).order_by(User.created_at.desc()).all()
    return jsonify({"admins": [a.to_dict(include_regions=True) for a in admins]})


@super_admin_bp.post("/admins")
@role_required("super_admin")
def sa_create_admin():
    actor = get_current_user()
    body = request.get_json(silent=True) or {}
    full_name = (body.get("full_name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    if len(full_name) < 2 or not email or "@" not in email:
        return jsonify({"error": "Valid full_name and email are required."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    muni_ids = body.get("municipality_ids") or []
    if body.get("municipality_id"):
        muni_ids = list({int(x) for x in [*muni_ids, body.get("municipality_id")]})
    else:
        muni_ids = list({int(x) for x in muni_ids})
    if not muni_ids:
        return jsonify({"error": "Assign at least one authorized municipality to the administrator."}), 400

    valid_munis = Municipality.query.filter(Municipality.id.in_(muni_ids)).all()
    if len(valid_munis) != len(muni_ids):
        return jsonify({"error": "One or more selected municipalities do not exist."}), 400

    temp_password = (body.get("temporary_password") or "").strip() or _gen_password()
    if len(temp_password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    primary = valid_munis[0]
    admin = User(
        full_name=full_name,
        email=email,
        phone=(body.get("phone") or "").strip() or None,
        role="admin",  # Strictly municipality admin
        municipality_id=primary.id,
        country=primary.country,
        state=primary.state,
        district=primary.district,
        city=primary.city,
        designation=(body.get("designation") or "Municipal Administrator").strip(),
        region_verified=True,
        region_verified_at=_utcnow(),
        must_change_password=bool(body.get("must_change_password", True)),
        is_active=True,
    )
    admin.set_password(temp_password)
    db.session.add(admin)
    db.session.flush()

    for m in valid_munis:
        db.session.add(
            AdminRegionPermission(
                admin_user_id=admin.id,
                municipality_id=m.id,
                ward_id=None,
                permission_level=(body.get("permission_level") or "full").strip(),
                assigned_by_user_id=actor.id,
            )
        )

    record_audit_log(
        action="admin_account_created",
        entity_type="user",
        entity_id=admin.id,
        actor_user_id=actor.id,
        details={"email": email, "municipality_ids": muni_ids},
    )
    db.session.commit()
    return (
        jsonify(
            {
                "message": "Municipal administrator account created.",
                "admin": admin.to_dict(include_regions=True),
                "temporary_password": temp_password,
            }
        ),
        201,
    )


@super_admin_bp.post("/admins/<int:admin_id>/regions")
@role_required("super_admin")
def sa_assign_admin_region(admin_id: int):
    actor = get_current_user()
    admin = db.session.get(User, admin_id)
    if not admin or admin.role != "admin":
        return jsonify({"error": "Municipal administrator not found."}), 404
    body = request.get_json(silent=True) or {}
    muni_id = body.get("municipality_id")
    if not muni_id:
        return jsonify({"error": "municipality_id is required."}), 400
    muni = db.session.get(Municipality, int(muni_id))
    if not muni:
        return jsonify({"error": "Municipality not found."}), 404

    ward_id = int(body["ward_id"]) if body.get("ward_id") not in (None, "") else None
    if ward_id is not None:
        w = db.session.get(RegionWard, ward_id)
        if not w or w.municipality_id != muni.id:
            return jsonify({"error": "Selected ward does not belong to this municipality."}), 400

    existing = AdminRegionPermission.query.filter_by(
        admin_user_id=admin.id, municipality_id=muni.id, ward_id=ward_id
    ).first()
    if existing:
        existing.permission_level = (body.get("permission_level") or "full").strip()
    else:
        db.session.add(
            AdminRegionPermission(
                admin_user_id=admin.id,
                municipality_id=muni.id,
                ward_id=ward_id,
                permission_level=(body.get("permission_level") or "full").strip(),
                assigned_by_user_id=actor.id,
            )
        )
    if not admin.municipality_id:
        admin.municipality_id = muni.id
    record_audit_log(
        action="admin_region_assigned",
        entity_type="user",
        entity_id=admin.id,
        actor_user_id=actor.id,
        details={"municipality_id": muni.id, "ward_id": ward_id},
    )
    db.session.commit()
    return jsonify({"message": "Region permission assigned.", "admin": admin.to_dict(include_regions=True)})


@super_admin_bp.delete("/admins/<int:admin_id>/regions/<int:perm_id>")
@role_required("super_admin")
def sa_revoke_admin_region(admin_id: int, perm_id: int):
    actor = get_current_user()
    perm = AdminRegionPermission.query.filter_by(id=perm_id, admin_user_id=admin_id).first()
    if not perm:
        return jsonify({"error": "Permission record not found."}), 404
    db.session.delete(perm)
    record_audit_log(
        action="admin_region_revoked",
        entity_type="user",
        entity_id=admin_id,
        actor_user_id=actor.id,
        details={"municipality_id": perm.municipality_id, "ward_id": perm.ward_id},
    )
    db.session.commit()
    return jsonify({"message": "Region permission revoked."})


@super_admin_bp.patch("/admins/<int:admin_id>/status")
@role_required("super_admin")
def sa_toggle_admin_status(admin_id: int):
    actor = get_current_user()
    admin = db.session.get(User, admin_id)
    if not admin or admin.role != "admin":
        return jsonify({"error": "Municipal administrator not found."}), 404
    body = request.get_json(silent=True) or {}
    admin.is_active = bool(body.get("is_active", not admin.is_active))
    record_audit_log(
        action="admin_status_updated",
        entity_type="user",
        entity_id=admin.id,
        actor_user_id=actor.id,
        details={"is_active": admin.is_active},
    )
    db.session.commit()
    return jsonify({"message": "Administrator status updated.", "admin": admin.to_dict(include_regions=True)})


@regions_bp.get("/admin/wards")
@role_required("admin", "super_admin")
def admin_list_wards():
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
    if err:
        return jsonify({"error": err}), 403
    if not muni_id:
        return jsonify({"error": "Select a municipality to list wards."}), 400
    wards = (
        RegionWard.query.filter_by(municipality_id=muni_id)
        .order_by(RegionWard.name.asc())
        .all()
    )
    return jsonify({"wards": [w.to_dict() for w in wards]})


@regions_bp.post("/admin/wards")
@role_required("admin", "super_admin")
def admin_create_ward():
    """Allow an authorized municipality admin or super-admin to add a ward inside their jurisdiction."""
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    req_muni = body.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
    if err:
        return jsonify({"error": err}), 403
    if not muni_id:
        return jsonify({"error": "Select a municipality first."}), 400
    muni = db.session.get(Municipality, muni_id)
    if not muni:
        return jsonify({"error": "Municipality not found."}), 404
    name = (body.get("name") or "").strip()
    if len(name) < 2:
        return jsonify({"error": "Ward name/number is required."}), 400
    if RegionWard.query.filter_by(municipality_id=muni.id, name=name).first():
        return jsonify({"error": f"Ward '{name}' already exists in {muni.name}."}), 409

    ward = RegionWard(
        municipality_id=muni.id,
        name=name,
        code=(body.get("code") or "").strip() or None,
        zone_type=(body.get("zone_type") or "ward").strip(),
        center_lat=muni.center_lat,
        center_lng=muni.center_lng,
        is_active=True,
    )
    db.session.add(ward)
    record_audit_log(
        action="ward_created",
        entity_type="region_ward",
        entity_id=f"{muni.code}:{name}",
        actor_user_id=user.id,
        details={"municipality_id": muni.id, "name": name},
    )
    db.session.commit()
    return jsonify({"message": "Ward added.", "ward": ward.to_dict()}), 201


@super_admin_bp.get("/audit-logs")
@role_required("super_admin")
def sa_audit_logs():
    rows = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(250).all()
    return jsonify({"logs": [r.to_dict() for r in rows], "total": len(rows)})


@super_admin_bp.get("/settings")
@role_required("super_admin")
def sa_list_settings():
    rows = PlatformSetting.query.order_by(PlatformSetting.key.asc()).all()
    return jsonify({"settings": [s.to_dict() for s in rows]})


@super_admin_bp.get("/sla/overview")
@role_required("super_admin")
def sa_sla_overview():
    """Platform-wide SLA monitoring across all Andhra Pradesh regions (Super Admin only)."""
    from app.services.sla_service import get_sla_monitoring_summary

    req_muni = request.args.get("municipality_id")
    muni_id = None
    if req_muni not in (None, ""):
        try:
            muni_id = int(req_muni)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400
    return jsonify(get_sla_monitoring_summary(municipality_id=muni_id))


@super_admin_bp.get("/officers")
@role_required("super_admin")
def sa_list_officers():
    """List active municipal officers (optionally filtered by municipality) for reassignment."""
    req_muni = request.args.get("municipality_id")
    q = User.query.filter_by(role="officer", is_active=True)
    if req_muni not in (None, ""):
        try:
            q = q.filter(User.municipality_id == int(req_muni))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400
    officers = q.order_by(User.full_name.asc()).all()
    return jsonify({"officers": [o.to_dict() for o in officers]})


@super_admin_bp.post("/complaints/<identifier>/remind")
@role_required("super_admin")
def sa_send_sla_reminder(identifier: str):
    from app.services.complaint_service import get_complaint_by_identifier
    from app.services.sla_service import send_sla_reminder

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    note = (request.get_json(silent=True) or {}).get("note")
    res = send_sla_reminder(complaint, actor=actor, note=note)
    return jsonify({"message": "Reminder dispatched to officer and municipal admin(s).", "reminder": res})


@super_admin_bp.post("/complaints/<identifier>/reassign")
@role_required("super_admin")
def sa_reassign_complaint(identifier: str):
    """Super Admin reassignment of a delayed complaint while preserving full assignment history."""
    from app.services.complaint_service import assign_department_to_complaint, get_complaint_by_identifier

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    body = request.get_json(silent=True) or {}
    officer_id = body.get("officer_id")
    if not officer_id:
        return jsonify({"error": "Select an officer to reassign this complaint."}), 400
    officer = db.session.get(User, int(officer_id))
    if not officer or officer.role != "officer" or not officer.is_active:
        return jsonify({"error": "Selected officer account not found or inactive."}), 404
    if complaint.municipality_id and officer.municipality_id and officer.municipality_id != complaint.municipality_id:
        return jsonify({"error": "Officer must belong to the same Andhra Pradesh municipality."}), 400

    dept = db.session.get(Department, officer.department_id) if officer.department_id else complaint.department
    if not dept:
        dept = Department.query.filter_by(municipality_id=complaint.municipality_id, is_active=True).first()
    if not dept:
        return jsonify({"error": "No active department found for this municipality."}), 400

    note = (body.get("note") or "").strip() or f"Reassigned by Super Admin {actor.full_name} due to SLA delay."
    updated = assign_department_to_complaint(
        complaint,
        department=dept,
        actor=actor,
        assigned_officer=officer,
        note=note,
    )
    return jsonify({
        "message": f"Complaint reassigned to {officer.full_name} ({dept.name}).",
        "complaint": updated.to_dict(include_details=True),
    })


@super_admin_bp.patch("/complaints/<identifier>/delay-reason")
@role_required("super_admin")
def sa_delay_reason(identifier: str):
    from app.services.complaint_service import get_complaint_by_identifier
    from app.services.sla_service import record_delay_reason

    actor = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    reason = ((request.get_json(silent=True) or {}).get("reason") or "").strip()
    if len(reason) < 5:
        return jsonify({"error": "Enter a delay reason (min 5 characters)."}), 400
    updated = record_delay_reason(complaint, actor=actor, reason=reason)
    return jsonify({"message": "Delay reason saved.", "complaint": updated.to_dict(include_details=True)})


@super_admin_bp.post("/sla/run-check")
@role_required("super_admin")
def sa_run_sla_check():
    from app.services.sla_service import run_sla_monitoring_cycle

    actor = get_current_user()
    return jsonify(run_sla_monitoring_cycle(actor_user_id=actor.id))
