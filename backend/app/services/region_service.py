"""Multi-region authorization, isolation, validation, and backfill service."""

from datetime import datetime, timezone

from app.extensions import db
from app.models import (
    DEFAULT_HIERARCHY_LABELS,
    DEFAULT_SLA_CONFIG,
    AdminRegionPermission,
    Complaint,
    Department,
    Feedback,
    Municipality,
    RegionWard,
    User,
)
from app.utils.geo import compute_bbox_from_radius, validate_point_in_municipality


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_default_municipality() -> Municipality | None:
    """Return the first active municipality (used strictly for legacy compatibility/backfill)."""
    kpm = Municipality.query.filter_by(code="KPM").first()
    if kpm:
        return kpm
    return Municipality.query.filter_by(is_active=True).order_by(Municipality.id.asc()).first()


def get_authorized_municipality_ids(user: User) -> list[int] | None:
    """Return municipality IDs the user is authorized to manage.

    Returns:
      - None for super_admin (platform-wide unrestricted access).
      - list[int] for admin (strictly from AdminRegionPermission; empty list = no access!).
      - list[int] for officer (their assigned municipality_id).
      - list[int] for citizen (their home municipality_id).
    """
    if user.role == "super_admin":
        return None
    if user.role == "admin":
        perms = AdminRegionPermission.query.filter_by(admin_user_id=user.id).all()
        ids = sorted({p.municipality_id for p in perms if p.municipality_id is not None})
        return ids
    if user.role == "officer":
        return [user.municipality_id] if user.municipality_id is not None else []
    if user.role == "citizen":
        return [user.municipality_id] if user.municipality_id is not None else []
    return []


def get_authorized_ward_ids_for_municipality(user: User, municipality_id: int) -> list[int] | None:
    """Return authorized ward IDs for an admin within a municipality, or None for ALL wards."""
    if user.role == "super_admin":
        return None
    if user.role == "admin":
        perms = AdminRegionPermission.query.filter_by(
            admin_user_id=user.id, municipality_id=municipality_id
        ).all()
        if not perms:
            return []
        if any(p.ward_id is None for p in perms):
            return None  # Full access to all wards in this municipality
        return sorted({p.ward_id for p in perms if p.ward_id is not None})
    if user.role == "officer":
        return [user.ward_id] if user.ward_id is not None else None
    return None


def get_authorized_regions_payload(user: User) -> list[dict]:
    """Return full serialized list of regions this admin/super_admin is allowed to select."""
    if user.role == "super_admin":
        munis = Municipality.query.order_by(Municipality.name.asc()).all()
        return [
            {
                **m.to_dict(include_wards=True, include_stats=True),
                "municipality_id": m.id,
                "permission_level": "super_admin",
                "all_wards": True,
                "authorized_ward_ids": [],
            }
            for m in munis
        ]
    if user.role == "admin":
        perms = AdminRegionPermission.query.filter_by(admin_user_id=user.id).all()
        grouped: dict[int, dict] = {}
        for p in perms:
            m = p.municipality
            if not m:
                continue
            if m.id not in grouped:
                grouped[m.id] = {
                    **m.to_dict(include_wards=False, include_stats=True),
                    "municipality_id": m.id,
                    "permission_level": p.permission_level,
                    "all_wards": False,
                    "authorized_ward_ids": [],
                    "wards": [],
                }
            if p.ward_id is None:
                grouped[m.id]["all_wards"] = True
            else:
                grouped[m.id]["authorized_ward_ids"].append(p.ward_id)
        results = []
        for mid, item in grouped.items():
            ward_q = RegionWard.query.filter_by(municipality_id=mid, is_active=True)
            if not item["all_wards"]:
                ward_q = ward_q.filter(RegionWard.id.in_(item["authorized_ward_ids"]))
            item["wards"] = [w.to_dict() for w in ward_q.order_by(RegionWard.name.asc()).all()]
            results.append(item)
        results.sort(key=lambda r: r["name"])
        return results
    return []


def resolve_admin_active_municipality_id(
    user: User, requested_municipality_id: int | str | None = None
) -> tuple[int | None, str | None]:
    """Validate an admin's selected municipality against backend AdminRegionPermission.

    Returns (municipality_id_or_None_for_super_admin_all, error_message_or_None).
    """
    req_id: int | None = None
    if requested_municipality_id is not None and str(requested_municipality_id).strip() != "":
        try:
            req_id = int(requested_municipality_id)
        except (TypeError, ValueError):
            return None, "Invalid region/municipality identifier."

    if user.role == "super_admin":
        if req_id is not None:
            if not db.session.get(Municipality, req_id):
                return None, "Selected municipality does not exist."
        return req_id, None

    allowed_ids = get_authorized_municipality_ids(user) or []
    if not allowed_ids:
        return None, "No authorized regions are assigned to your administrator account."

    if req_id is not None:
        if req_id not in allowed_ids:
            return None, "Access denied: you are not authorized to access this region/municipality."
        return req_id, None

    # Default to user's primary municipality if authorized, else first authorized region
    if user.municipality_id in allowed_ids:
        return user.municipality_id, None
    return allowed_ids[0], None


def can_user_access_municipality(user: User, municipality_id: int | None) -> bool:
    """Return True if the authenticated user is authorized for the given municipality_id."""
    if user.role == "super_admin":
        return True
    if municipality_id is None:
        return user.role == "admin" and bool(get_authorized_municipality_ids(user))
    allowed = get_authorized_municipality_ids(user)
    return allowed is None or municipality_id in allowed


def can_user_access_complaint(user: User, complaint: Complaint) -> tuple[bool, str | None]:
    """Strict backend authorization check for reading or managing a complaint."""
    if user.role == "super_admin":
        return True, None
    if user.role == "citizen":
        if complaint.citizen_id != user.id:
            return False, "You do not have access to another citizen's complaint."
        return True, None
    if user.role == "officer":
        if user.municipality_id and complaint.municipality_id and complaint.municipality_id != user.municipality_id:
            return False, "Complaint belongs to another municipality outside your jurisdiction."
        # Officer can access if explicitly assigned to them OR matching their department
        if complaint.assigned_officer_id == user.id:
            return True, None
        if user.department_id is not None and complaint.department_id != user.department_id:
            return False, "Complaint belongs to another department."
        return True, None
    if user.role == "admin":
        allowed_munis = get_authorized_municipality_ids(user) or []
        if not allowed_munis:
            return False, "No regions are assigned to your administrator account."
        if complaint.municipality_id is None or complaint.municipality_id not in allowed_munis:
            return False, "Access denied: complaint belongs to an unauthorized region."
        allowed_wards = get_authorized_ward_ids_for_municipality(user, complaint.municipality_id)
        if allowed_wards is not None and complaint.ward_id not in allowed_wards:
            return False, "Access denied: complaint belongs to an unauthorized ward/zone."
        return True, None
    return False, "Insufficient permissions."


def scope_complaint_query_for_user(query, user: User, requested_municipality_id: int | str | None = None):
    """Apply strict regional and role-based filtering to a SQLAlchemy Complaint query."""
    if user.role == "super_admin":
        if requested_municipality_id not in (None, ""):
            try:
                query = query.filter(Complaint.municipality_id == int(requested_municipality_id))
            except (TypeError, ValueError):
                return query.filter(Complaint.id == -1), "Invalid municipality filter."
        return query, None

    if user.role == "citizen":
        return query.filter(Complaint.citizen_id == user.id), None

    if user.role == "officer":
        if user.municipality_id:
            query = query.filter(Complaint.municipality_id == user.municipality_id)
        if user.department_id:
            query = query.filter(
                (Complaint.department_id == user.department_id)
                | (Complaint.assigned_officer_id == user.id)
            )
        return query, None

    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, requested_municipality_id)
        if err:
            return query.filter(Complaint.id == -1), err
        query = query.filter(Complaint.municipality_id == muni_id)
        allowed_wards = get_authorized_ward_ids_for_municipality(user, muni_id)
        if allowed_wards is not None:
            query = query.filter(Complaint.ward_id.in_(allowed_wards))
        return query, None

    return query.filter(Complaint.id == -1), "Unauthorized role."


def validate_citizen_complaint_location(
    *,
    citizen: User,
    latitude: float,
    longitude: float,
    requested_municipality_id: int | None = None,
    ward_name: str | None = None,
    postal_code: str | None = None,
    address_label: str | None = None,
    is_manual_fallback: bool = False,
) -> dict:
    """Strictly validate that a citizen's complaint falls inside their registered & verified home jurisdiction."""
    if citizen.role != "citizen":
        # Staff/admin submitting field tickets still validate against their assigned municipality if any
        muni = db.session.get(Municipality, citizen.municipality_id) if citizen.municipality_id else None
        if muni:
            geo_check = validate_point_in_municipality(latitude, longitude, muni)
            return {
                "allowed": geo_check["is_inside"],
                "municipality": muni,
                "method": geo_check["method"],
                "distance_km": geo_check["distance_km"],
                "message": geo_check["message"],
            }
        return {
            "allowed": True,
            "municipality": get_default_municipality(),
            "method": "staff_override",
            "distance_km": 0.0,
            "message": "Staff submission verified.",
        }

    if not citizen.municipality_id:
        return {
            "allowed": False,
            "municipality": None,
            "method": "missing_home_region",
            "distance_km": None,
            "message": (
                "Your account does not have a registered home municipality yet. "
                "Please update your region via a Region Change Request in your Profile before submitting complaints."
            ),
        }

    if not citizen.region_verified:
        return {
            "allowed": False,
            "municipality": db.session.get(Municipality, citizen.municipality_id),
            "method": "region_unverified",
            "distance_km": None,
            "message": (
                "Your registered residential region is pending verification. "
                "Complaints can only be submitted once your home jurisdiction is verified."
            ),
        }

    # Block frontend/request tampering attempting to submit under another municipality ID
    if requested_municipality_id is not None and int(requested_municipality_id) != int(citizen.municipality_id):
        home_muni = db.session.get(Municipality, citizen.municipality_id)
        return {
            "allowed": False,
            "municipality": home_muni,
            "method": "municipality_mismatch",
            "distance_km": None,
            "message": (
                f"Cross-region submission blocked: your account is registered in "
                f"{home_muni.name if home_muni else 'another municipality'}. "
                "You cannot submit complaints for a different municipality."
            ),
        }

    home_muni = db.session.get(Municipality, citizen.municipality_id)
    if not home_muni or not home_muni.is_active:
        return {
            "allowed": False,
            "municipality": home_muni,
            "method": "inactive_municipality",
            "distance_km": None,
            "message": "Your registered municipality is currently inactive on the platform.",
        }

    # Reject if citizen explicitly entered a postal code belonging ONLY to another municipality
    clean_postal = (postal_code or "").strip()
    if clean_postal:
        other_munis = Municipality.query.filter(Municipality.id != home_muni.id, Municipality.is_active.is_(True)).all()
        home_codes = {str(x).strip() for x in (home_muni.postal_codes or [])}
        for w in home_muni.wards.filter_by(is_active=True).all():
            home_codes.update(str(x).strip() for x in (w.postal_codes or []))
        if clean_postal not in home_codes:
            for other in other_munis:
                other_codes = {str(x).strip() for x in (other.postal_codes or [])}
                for w in other.wards.filter_by(is_active=True).all():
                    other_codes.update(str(x).strip() for x in (w.postal_codes or []))
                if clean_postal in other_codes:
                    return {
                        "allowed": False,
                        "municipality": home_muni,
                        "method": "postal_code_mismatch",
                        "distance_km": None,
                        "message": (
                            f"Postal code '{clean_postal}' belongs to {other.name}, "
                            f"which is outside your registered service jurisdiction ({home_muni.name})."
                        ),
                    }

    # Reject if manually typed address explicitly names a DIFFERENT active municipality city without home city
    clean_addr = (address_label or "").strip().lower()
    if clean_addr and home_muni.city.lower() not in clean_addr:
        for other in Municipality.query.filter(Municipality.id != home_muni.id, Municipality.is_active.is_(True)).all():
            if other.city and len(other.city) >= 4 and other.city.lower() in clean_addr:
                return {
                    "allowed": False,
                    "municipality": home_muni,
                    "method": "address_city_mismatch",
                    "distance_km": None,
                    "message": (
                        f"The address appears to be in {other.city} ({other.name}), "
                        f"outside your registered home jurisdiction ({home_muni.name})."
                    ),
                }

    # Validate coordinates against home municipality polygon / bbox / Haversine radius
    geo_check = validate_point_in_municipality(latitude, longitude, home_muni)
    method = "manual_ward_postal" if (is_manual_fallback and geo_check["is_inside"]) else geo_check["method"]
    if not geo_check["is_inside"]:
        return {
            "allowed": False,
            "municipality": home_muni,
            "method": method,
            "distance_km": geo_check["distance_km"],
            "message": geo_check["message"],
        }

    # Match optional ward_id inside citizen's municipality
    matched_ward = None
    if ward_name and ward_name.strip():
        matched_ward = (
            RegionWard.query.filter(
                RegionWard.municipality_id == home_muni.id,
                RegionWard.name.ilike(f"%{ward_name.strip()}%"),
            ).first()
        )

    return {
        "allowed": True,
        "municipality": home_muni,
        "ward": matched_ward,
        "method": method,
        "distance_km": geo_check["distance_km"],
        "message": geo_check["message"],
    }


def verify_citizen_home_region(
    *,
    municipality: Municipality,
    postal_code: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    ward: RegionWard | None = None,
) -> tuple[bool, str]:
    """Verify residential region details during citizen registration or region change."""
    if not municipality or not municipality.is_active:
        return False, "Selected municipality is invalid or inactive."

    if ward and ward.municipality_id != municipality.id:
        return False, "Selected ward/zone does not belong to the chosen municipality."

    clean_postal = (postal_code or "").strip()
    if clean_postal:
        known_codes = {str(x).strip() for x in (municipality.postal_codes or [])}
        for w in municipality.wards.filter_by(is_active=True).all():
            known_codes.update(str(x).strip() for x in (w.postal_codes or []))
        if known_codes and clean_postal not in known_codes:
            # Check if postal code belongs to a different municipality explicitly
            for other in Municipality.query.filter(Municipality.id != municipality.id).all():
                other_codes = {str(x).strip() for x in (other.postal_codes or [])}
                if clean_postal in other_codes:
                    return (
                        False,
                        f"Postal code '{clean_postal}' does not match {municipality.name}; it belongs to {other.name}.",
                    )

    if latitude is not None and longitude is not None:
        check = validate_point_in_municipality(latitude, longitude, municipality)
        if not check["is_inside"]:
            return (
                False,
                f"Provided home GPS location is outside {municipality.name} boundary ({check['distance_km']} km from center, limit {check['radius_km']} km).",
            )

    return True, f"Home jurisdiction verified for {municipality.name}."


def seed_and_backfill_regions() -> dict:
    """Idempotently seed Kuppam (for existing records), Bengaluru & Hyderabad demo municipalities,
    super_admin account, and backfill existing users, departments, complaints & feedback safely.
    """
    now = _utcnow()

    seed_munis = [
        {
            "name": "Kuppam Municipality",
            "slug": "kuppam-municipality",
            "code": "KPM",
            "municipality_type": "municipality",
            "country": "India",
            "state": "Andhra Pradesh",
            "district": "Chittoor",
            "city": "Kuppam",
            "center_lat": 12.7488,
            "center_lng": 78.3422,
            "radius_km": 18.0,
            "postal_codes": ["517425", "517426"],
            "contact_email": "commissioner@kuppam.civicfix.ai",
            "contact_phone": "+91-8570-255000",
            "wards": [
                "Ward 1 - Town Center",
                "Ward 2 - Old Kuppam",
                "Ward 3 - Market Area",
                "Ward 4 - Bus Stand Road",
                "Ward 5 - Railway Station",
                "Ward 6 - Gandhi Nagar",
                "Ward 7 - Palace Road",
                "Ward 8 - Temple Street",
                "Ward 9 - Vidyanagar",
                "Ward 10 - Outer Ring",
            ],
            "departments": [],  # Uses existing migrated departments!
        },
    ]

    muni_map: dict[str, Municipality] = {}
    for item in seed_munis:
        m = Municipality.query.filter_by(code=item["code"]).first()
        if not m:
            bbox = compute_bbox_from_radius(item["center_lat"], item["center_lng"], item["radius_km"])
            m = Municipality(
                name=item["name"],
                slug=item["slug"],
                code=item["code"],
                municipality_type=item["municipality_type"],
                country=item["country"],
                state=item["state"],
                district=item["district"],
                city=item["city"],
                center_lat=item["center_lat"],
                center_lng=item["center_lng"],
                radius_km=item["radius_km"],
                min_lat=bbox["min_lat"],
                max_lat=bbox["max_lat"],
                min_lng=bbox["min_lng"],
                max_lng=bbox["max_lng"],
                hierarchy_labels=list(DEFAULT_HIERARCHY_LABELS),
                sla_config=dict(DEFAULT_SLA_CONFIG),
                postal_codes=item["postal_codes"],
                contact_email=item["contact_email"],
                contact_phone=item["contact_phone"],
                is_active=True,
            )
            db.session.add(m)
            db.session.flush()
        muni_map[item["code"]] = m

        for idx, wname in enumerate(item["wards"], start=1):
            exists = RegionWard.query.filter_by(municipality_id=m.id, name=wname).first()
            if not exists:
                db.session.add(
                    RegionWard(
                        municipality_id=m.id,
                        name=wname,
                        code=f"{item['code']}-W{idx:02d}",
                        zone_type="zone" if "Zone" in wname or "Circle" in wname else "ward",
                        center_lat=item["center_lat"],
                        center_lng=item["center_lng"],
                        postal_codes=item["postal_codes"],
                        is_active=True,
                    )
                )

        for dname, dslug, ddesc in item["departments"]:
            if not Department.query.filter_by(municipality_id=m.id, slug=dslug).first():
                db.session.add(
                    Department(
                        municipality_id=m.id,
                        name=dname,
                        slug=dslug,
                        description=ddesc,
                        contact_email=f"{dslug}@{m.code.lower()}.civicfix.ai",
                        is_active=True,
                    )
                )

    db.session.flush()
    kuppam = muni_map["KPM"]

    # Backfill existing departments lacking municipality_id -> Kuppam Municipality
    dept_backfilled = Department.query.filter(Department.municipality_id.is_(None)).update(
        {"municipality_id": kuppam.id}, synchronize_session=False
    )

    # Backfill existing users lacking municipality_id -> Kuppam Municipality (preserve all accounts!)
    users_backfilled = 0
    for u in User.query.filter(User.role != "super_admin").all():
        changed = False
        if u.municipality_id is None:
            u.municipality_id = kuppam.id
            changed = True
        if not u.country:
            m = db.session.get(Municipality, u.municipality_id)
            if m:
                u.country = m.country
                u.state = m.state
                u.district = m.district
                u.city = m.city
                u.postal_code = u.postal_code or (m.postal_codes[0] if m.postal_codes else None)
                u.home_latitude = u.home_latitude if u.home_latitude is not None else m.center_lat
                u.home_longitude = u.home_longitude if u.home_longitude is not None else m.center_lng
                u.region_verified = True
                u.region_verified_at = u.region_verified_at or now
                changed = True
        if changed:
            users_backfilled += 1

    # Ensure existing Kuppam admin has AdminRegionPermission for Kuppam
    for admin_u in User.query.filter_by(role="admin").all():
        has_perm = AdminRegionPermission.query.filter_by(admin_user_id=admin_u.id).first()
        if not has_perm and admin_u.municipality_id:
            db.session.add(
                AdminRegionPermission(
                    admin_user_id=admin_u.id,
                    municipality_id=admin_u.municipality_id,
                    ward_id=None,
                    permission_level="full",
                )
            )

    # Backfill existing complaints lacking municipality_id -> Kuppam Municipality
    complaints_backfilled = 0
    kpm_wards = RegionWard.query.filter_by(municipality_id=kuppam.id).all()
    for c in Complaint.query.filter(Complaint.municipality_id.is_(None)).all():
        c.municipality_id = kuppam.id
        c.country = c.country or kuppam.country
        c.state = c.state or kuppam.state
        c.district = c.district or kuppam.district
        c.city = c.city or kuppam.city
        c.postal_code = c.postal_code or "517425"
        c.location_validated = True
        c.location_validation_method = c.location_validation_method or "legacy_backfill"
        c.citizen_priority = c.citizen_priority or c.priority
        if c.ward and not c.ward_id:
            for w in kpm_wards:
                if w.name.lower() == c.ward.lower() or c.ward.lower() in w.name.lower():
                    c.ward_id = w.id
                    break
        complaints_backfilled += 1

    # Backfill feedback municipality_id & department_id from linked complaint
    for fb in Feedback.query.filter(Feedback.municipality_id.is_(None)).all():
        if fb.complaint:
            fb.municipality_id = fb.complaint.municipality_id or kuppam.id
            fb.department_id = fb.complaint.department_id

    from app.services.ap_geo_master import seed_ap_geographical_master

    master_stats = seed_ap_geographical_master(seed_departments=True)
    db.session.commit()
    return {
        "municipalities": len(muni_map),
        "departments_backfilled": dept_backfilled,
        "users_backfilled": users_backfilled,
        "complaints_backfilled": complaints_backfilled,
        "ap_master": master_stats,
    }
