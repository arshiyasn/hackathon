"""Complaint CRUD, protected map GeoJSON, multi-photo uploads, withdrawal, feedback & geocoding."""

import json
import urllib.parse
import urllib.request

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from flask_jwt_extended import jwt_required

from app.extensions import db
from app.models import (
    Category,
    Complaint,
    ComplaintImage,
    ComplaintStatusHistory,
    Department,
    Municipality,
    User,
)
from app.services.ai_assistant import (
    assist_complaint_draft,
    find_similar_complaints_pre_submit,
)
from app.services.ai_recommender import recommend_officers_for_complaint
from app.services.ai_service import verify_complaint
from app.services.analytics_service import build_geojson_collection
from app.services.audit_service import record_audit_log
from app.services.complaint_service import (
    apply_complaint_filters,
    assign_department_to_complaint,
    create_complaint_record,
    get_complaint_by_identifier,
    get_setting_int,
    override_complaint_priority,
    reopen_complaint,
    submit_complaint_feedback,
    support_existing_complaint,
    update_complaint_status,
    withdraw_complaint,
)
from app.services.notification_service import notify_admins
from app.services.region_service import (
    can_user_access_complaint,
    resolve_admin_active_municipality_id,
    validate_citizen_complaint_location,
)
from app.schemas.complaint_schema import (
    ComplaintAssignSchema,
    ComplaintCreateSchema,
    ComplaintPriorityOverrideSchema,
    ComplaintReopenSchema,
    ComplaintStatusUpdateSchema,
    ComplaintWithdrawSchema,
    FeedbackCreateSchema,
)
from app.utils.decorators import get_current_user, role_required
from app.utils.file_upload import save_validated_image
from app.utils.rate_limit import rate_limit

complaints_bp = Blueprint("complaints", __name__, url_prefix="/api")
uploads_bp = Blueprint("uploads", __name__)

create_schema = ComplaintCreateSchema()
assign_schema = ComplaintAssignSchema()
status_schema = ComplaintStatusUpdateSchema()
withdraw_schema = ComplaintWithdrawSchema()
reopen_schema = ComplaintReopenSchema()
priority_override_schema = ComplaintPriorityOverrideSchema()
feedback_schema = FeedbackCreateSchema()


def _officer_can_manage(user, complaint: Complaint) -> bool:
    """Restrict officers/admins strictly to authorized region and department."""
    ok, _msg = can_user_access_complaint(user, complaint)
    return ok


def _collect_image_files(field_names: tuple[str, ...]) -> list:
    files = []
    seen = set()
    for name in field_names:
        for f in request.files.getlist(name):
            if f and f.filename and id(f) not in seen:
                files.append(f)
                seen.add(id(f))
    return files


@complaints_bp.get("/categories")
def list_public_categories():
    """Public list of active complaint categories & category-specific upload guidelines."""
    categories = Category.query.filter_by(is_active=True).order_by(Category.name.asc()).all()
    return jsonify({"categories": [c.to_dict() for c in categories]})


@complaints_bp.post("/ai/assist")
@jwt_required()
@rate_limit(max_requests=40, window_seconds=60, key_prefix="ai_assist")
def ai_complaint_assistant():
    """Analyze a citizen's draft complaint text and suggest category, title, dept, priority & tips."""
    body = request.get_json(silent=True) or {}
    description = (body.get("description") or "").strip()
    title = (body.get("title") or "").strip()
    if len(f"{title} {description}".strip()) < 5:
        return jsonify({"error": "Enter at least 5 characters describing the civic issue."}), 400
    lat = body.get("latitude")
    lng = body.get("longitude")
    try:
        lat = float(lat) if lat is not None and lat != "" else None
        lng = float(lng) if lng is not None and lng != "" else None
    except (TypeError, ValueError):
        lat, lng = None, None
    return jsonify(
        assist_complaint_draft(description=description, title=title, latitude=lat, longitude=lng)
    )


@complaints_bp.post("/ai/check-duplicates")
@jwt_required()
@rate_limit(max_requests=30, window_seconds=60, key_prefix="ai_dup_check")
def check_pre_submit_duplicates():
    """Return privacy-safe similar nearby complaints before submission."""
    body = request.get_json(silent=True) or {}
    try:
        lat = float(body.get("latitude"))
        lng = float(body.get("longitude"))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid latitude and longitude are required."}), 400
    return jsonify(
        find_similar_complaints_pre_submit(
            category=(body.get("category") or "").strip(),
            title=(body.get("title") or "").strip(),
            description=(body.get("description") or "").strip(),
            latitude=lat,
            longitude=lng,
        )
    )


@complaints_bp.get("/geocode/reverse")
@jwt_required()
@rate_limit(max_requests=20, window_seconds=60, key_prefix="geocode_reverse")
def reverse_geocode():
    """Reverse-geocode lat/lng via OpenStreetMap Nominatim with graceful fallback."""
    try:
        lat = float(request.args.get("lat", ""))
        lng = float(request.args.get("lng", ""))
    except ValueError:
        return jsonify({"error": "Valid lat and lng query parameters are required."}), 400

    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return jsonify({"error": "Coordinates out of bounds."}), 400

    params = urllib.parse.urlencode(
        {"format": "jsonv2", "lat": f"{lat:.6f}", "lon": f"{lng:.6f}", "zoom": 17, "addressdetails": 1}
    )
    url = f"https://nominatim.openstreetmap.org/reverse?{params}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CivicFixAI-Kuppam/1.0 (civic-grievance-platform)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        addr = payload.get("address") or {}
        ward_hint = addr.get("suburb") or addr.get("neighbourhood") or addr.get("quarter") or ""
        return jsonify(
            {
                "available": True,
                "latitude": lat,
                "longitude": lng,
                "display_name": payload.get("display_name") or f"{lat:.5f}, {lng:.5f}",
                "ward_hint": ward_hint,
                "address": addr,
            }
        )
    except Exception:
        return jsonify(
            {
                "available": False,
                "latitude": lat,
                "longitude": lng,
                "display_name": f"GPS ({lat:.5f}, {lng:.5f})",
                "ward_hint": "",
                "message": "Address lookup service unreachable. Please enter the street/landmark manually.",
            }
        )


@complaints_bp.get("/complaints/map")
@role_required("admin", "officer")
def complaints_geojson_map():
    """Restricted GeoJSON FeatureCollection for Administrators & authorized Officers only."""
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    muni_obj = None
    if user.role == "admin":
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
        muni_obj = db.session.get(Municipality, muni_id) if muni_id else None
    elif user.role == "officer" and user.municipality_id:
        muni_obj = db.session.get(Municipality, user.municipality_id)
    elif user.role == "super_admin" and req_muni:
        try:
            muni_obj = db.session.get(Municipality, int(req_muni))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id."}), 400

    query = apply_complaint_filters(
        Complaint.query, user=user, filters=request.args, requested_municipality_id=req_muni
    )
    complaints = query.order_by(Complaint.created_at.desc()).limit(500).all()
    return jsonify(build_geojson_collection(complaints, municipality=muni_obj))


@complaints_bp.post("/complaints")
@jwt_required()
@rate_limit(max_requests=20, window_seconds=60, key_prefix="complaint_create")
def create_complaint():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required."}), 401

    if request.content_type and "multipart/form-data" in request.content_type:
        raw_data = request.form.to_dict()
        image_files = _collect_image_files(("images", "image", "photo"))
    else:
        raw_data = request.get_json(silent=True) or {}
        image_files = []

    max_images = max(1, get_setting_int("max_images_per_complaint", 5))
    if len(image_files) > max_images:
        return jsonify({"error": f"You can upload at most {max_images} photographs per complaint."}), 400

    # Extract optional region validation fields before marshmallow strict load
    req_muni_id = raw_data.pop("municipality_id", None)
    postal_code = raw_data.pop("postal_code", None)
    locality = raw_data.pop("locality", None)
    is_manual_fallback = str(raw_data.pop("is_manual_fallback", "false")).lower() in ("1", "true", "yes")
    if req_muni_id not in (None, ""):
        try:
            req_muni_id = int(req_muni_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid municipality_id supplied."}), 400
    else:
        req_muni_id = None

    payload = create_schema.load(raw_data)

    # STRICT BACKEND REGION & JURISDICTION CHECK (cannot be bypassed by GPS/manual entry/tampering)
    loc_check = validate_citizen_complaint_location(
        citizen=user,
        latitude=payload["latitude"],
        longitude=payload["longitude"],
        requested_municipality_id=req_muni_id,
        ward_name=payload.get("ward"),
        postal_code=postal_code,
        address_label=payload.get("address_label"),
        is_manual_fallback=is_manual_fallback,
    )
    if not loc_check["allowed"]:
        record_audit_log(
            action="complaint_blocked_outside_region",
            entity_type="complaint",
            entity_id=user.id,
            actor_user_id=user.id,
            details={
                "method": loc_check["method"],
                "distance_km": loc_check["distance_km"],
                "lat": payload["latitude"],
                "lng": payload["longitude"],
            },
        )
        db.session.commit()
        return (
            jsonify(
                {
                    "error": loc_check["message"],
                    "code": "OUTSIDE_REGISTERED_REGION",
                    "validation_method": loc_check["method"],
                    "distance_km": loc_check["distance_km"],
                }
            ),
            403,
        )

    uploaded_metas = []
    seen_hashes = set()
    for file_storage in image_files:
        try:
            meta = save_validated_image(file_storage)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if meta["sha256_hash"] in seen_hashes:
            continue
        seen_hashes.add(meta["sha256_hash"])
        uploaded_metas.append(meta)

    matched_ward = loc_check.get("ward")
    complaint = create_complaint_record(
        citizen=user,
        title=payload["title"],
        category=payload["category"],
        description=payload["description"],
        latitude=payload["latitude"],
        longitude=payload["longitude"],
        address_label=payload.get("address_label"),
        ward=payload.get("ward"),
        priority=payload.get("priority"),
        uploaded_images_meta=uploaded_metas,
        municipality=loc_check.get("municipality"),
        ward_id=matched_ward.id if matched_ward else None,
        locality=locality,
        postal_code=postal_code,
        location_validated=True,
        location_validation_method=loc_check["method"],
    )

    return (
        jsonify(
            {
                "message": "Complaint submitted and analyzed by CivicFix AI.",
                "complaint": complaint.to_dict(include_details=True),
            }
        ),
        201,
    )


@complaints_bp.get("/complaints")
@jwt_required()
def list_complaints():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required."}), 401

    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    if user.role == "admin":
        _muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403

    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 20, type=int)))

    query = apply_complaint_filters(
        Complaint.query, user=user, filters=request.args, requested_municipality_id=req_muni
    )
    pagination = query.order_by(Complaint.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify(
        {
            "complaints": [c.to_dict() for c in pagination.items],
            "pagination": {
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
                "pages": pagination.pages,
            },
        }
    )


@complaints_bp.get("/complaints/<identifier>")
@jwt_required()
def get_complaint(identifier: str):
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404

    if user.role == "citizen" and complaint.citizen_id != user.id:
        return jsonify({"error": "You do not have access to this complaint."}), 403
    if not _officer_can_manage(user, complaint):
        return jsonify({"error": "Complaint belongs to another department."}), 403

    return jsonify({"complaint": complaint.to_dict(include_details=True)})


@complaints_bp.post("/complaints/<identifier>/withdraw")
@jwt_required()
def withdraw_complaint_route(identifier: str):
    """Allow owning citizen to withdraw an eligible complaint with a mandatory reason."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if complaint.citizen_id != user.id:
        return jsonify({"error": "You can only withdraw your own complaints."}), 403
    if complaint.status == "withdrawn":
        return jsonify({"error": "This complaint has already been withdrawn."}), 409
    if complaint.status == "resolved":
        return jsonify({"error": "Resolved complaints cannot be withdrawn."}), 400
    if complaint.status == "rejected":
        return jsonify({"error": "Rejected complaints cannot be withdrawn."}), 400

    payload = withdraw_schema.load(request.get_json(silent=True) or {})
    reason_text = (payload.get("reason") or "").strip() or "No reason provided by citizen."
    updated = withdraw_complaint(complaint, citizen=user, reason=reason_text)
    return jsonify(
        {
            "message": f"Complaint {updated.tracking_code} has been withdrawn.",
            "complaint": updated.to_dict(include_details=True),
        }
    )


@complaints_bp.post("/complaints/<identifier>/support")
@jwt_required()
def support_complaint_route(identifier: str):
    """Allow an authenticated citizen to support an existing nearby complaint."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if complaint.status in ("rejected", "withdrawn"):
        return jsonify({"error": "Cannot support a rejected or withdrawn complaint."}), 400

    _, created = support_existing_complaint(complaint, user=user)
    return jsonify(
        {
            "message": (
                f"You supported {complaint.tracking_code}."
                if created
                else f"You have already supported {complaint.tracking_code}."
            ),
            "already_supported": not created,
            "support_count": len(complaint.supports),
            "tracking_code": complaint.tracking_code,
        }
    )


@complaints_bp.post("/complaints/<identifier>/reopen")
@jwt_required()
def reopen_complaint_route(identifier: str):
    """Allow owning citizen to reopen a resolved complaint if issue remains unresolved."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if complaint.citizen_id != user.id:
        return jsonify({"error": "You can only reopen your own complaints."}), 403
    if complaint.status != "resolved":
        return jsonify({"error": "Only resolved complaints can be reopened."}), 400

    payload = reopen_schema.load(request.get_json(silent=True) or {})
    updated = reopen_complaint(complaint, citizen=user, reason=payload["reason"])
    return jsonify(
        {
            "message": f"Complaint {updated.tracking_code} has been reopened for follow-up.",
            "complaint": updated.to_dict(include_details=True),
        }
    )


@complaints_bp.patch("/admin/complaints/<identifier>/priority")
@role_required("admin")
def admin_override_priority(identifier: str):
    """Allow authorized administrator to override AI priority with mandatory reason."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403

    payload = priority_override_schema.load(request.get_json(silent=True) or {})
    updated = override_complaint_priority(
        complaint,
        actor=user,
        new_priority=payload["priority"],
        reason=payload["reason"],
        source="admin_override",
    )
    return jsonify(
        {
            "message": f"Priority updated to {updated.priority}.",
            "complaint": updated.to_dict(include_details=True),
        }
    )


@complaints_bp.post("/admin/complaints/<identifier>/priority/approve")
@role_required("admin")
def admin_approve_ai_priority(identifier: str):
    """Allow authorized administrator to formally approve the AI-recommended priority."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403

    ai_rec = complaint.ai_recommended_priority or (
        complaint.latest_verification.suggested_priority if complaint.latest_verification else None
    )
    if not ai_rec:
        return jsonify({"error": "No AI priority recommendation available for this complaint."}), 400

    updated = override_complaint_priority(
        complaint,
        actor=user,
        new_priority=ai_rec,
        reason="Administrator approved AI-recommended priority.",
        source="admin_approved",
    )
    return jsonify(
        {
            "message": f"AI-recommended priority ({ai_rec}) approved.",
            "complaint": updated.to_dict(include_details=True),
        }
    )


@complaints_bp.get("/complaints/<identifier>/priority-history")
@jwt_required()
def get_priority_history_route(identifier: str):
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403
    return jsonify(
        {
            "tracking_code": complaint.tracking_code,
            "priority": complaint.priority,
            "citizen_priority": complaint.citizen_priority,
            "ai_recommended_priority": complaint.ai_recommended_priority,
            "final_priority_approved": bool(complaint.final_priority_approved),
            "history": [ph.to_dict() for ph in complaint.priority_history],
        }
    )


@complaints_bp.post("/complaints/<identifier>/acknowledge")
@role_required("officer", "admin")
def officer_acknowledge_complaint(identifier: str):
    """Allow the assigned officer (or authorized admin) to formally acknowledge a complaint."""
    from datetime import datetime, timezone
    from app.services.notification_service import create_notification

    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403
    if complaint.status in ("resolved", "rejected", "withdrawn"):
        return jsonify({"error": f"Cannot acknowledge a {complaint.status} complaint."}), 400

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not complaint.acknowledged_at:
        complaint.acknowledged_at = now
        complaint.acknowledged_by_id = user.id
    if not complaint.first_response_at:
        complaint.first_response_at = now
    if complaint.sla_status in ("awaiting_acknowledgement", "unacknowledged", "ack_reminder_due"):
        complaint.sla_status = "on_track"
    complaint.reassignment_requested = False

    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=user.id,
            status=complaint.status,
            note=f"Complaint acknowledged by {user.full_name}.",
            created_at=now,
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="acknowledged",
        alert_level="info",
        title=f"Complaint {complaint.tracking_code} Acknowledged",
        message=f"Officer {user.full_name} has acknowledged your complaint and will inspect it shortly.",
        responsible_name=user.full_name,
        deadline_at=complaint.sla_deadline_at,
    )
    record_audit_log(
        action="officer_acknowledged_complaint",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=user.id,
    )
    db.session.commit()
    return jsonify({"message": "Complaint acknowledged.", "complaint": complaint.to_dict(include_details=True)})


@complaints_bp.post("/complaints/<identifier>/start-work")
@role_required("officer", "admin")
def officer_start_work(identifier: str):
    """Transition an acknowledged/assigned complaint to In Progress and notify citizen."""
    from datetime import datetime, timezone
    from app.services.notification_service import create_notification

    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403
    if complaint.status in ("resolved", "rejected", "withdrawn"):
        return jsonify({"error": f"Cannot start work on a {complaint.status} complaint."}), 400

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not complaint.acknowledged_at:
        complaint.acknowledged_at = now
        complaint.acknowledged_by_id = user.id
    if not complaint.first_response_at:
        complaint.first_response_at = now
    if not complaint.work_started_at:
        complaint.work_started_at = now
    complaint.status = "in_progress"
    if complaint.sla_status in ("awaiting_acknowledgement", "unacknowledged", "ack_reminder_due"):
        complaint.sla_status = "on_track"

    note = (request.get_json(silent=True) or {}).get("note") or f"Field work started by {user.full_name}."
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=user.id,
            status="in_progress",
            note=note[:500],
            created_at=now,
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="in_progress",
        alert_level="info",
        title=f"Work Started: {complaint.tracking_code}",
        message=f"Field work has begun on your complaint by {user.full_name}.",
        responsible_name=user.full_name,
        deadline_at=complaint.sla_deadline_at,
    )
    record_audit_log(
        action="officer_started_work",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=user.id,
    )
    db.session.commit()
    return jsonify({"message": "Work started.", "complaint": complaint.to_dict(include_details=True)})


@complaints_bp.post("/complaints/<identifier>/accept")
@role_required("officer", "admin")
def officer_accept_complaint(identifier: str):
    """Allow an assigned officer to acknowledge/accept a complaint and start work."""
    from datetime import datetime, timezone
    from app.services.notification_service import create_notification

    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not complaint.acknowledged_at:
        complaint.acknowledged_at = now
        complaint.acknowledged_by_id = user.id
    if not complaint.first_response_at:
        complaint.first_response_at = now
    if not complaint.work_started_at:
        complaint.work_started_at = now
    if complaint.status == "assigned":
        complaint.status = "in_progress"
    if complaint.sla_status in ("awaiting_acknowledgement", "unacknowledged", "ack_reminder_due"):
        complaint.sla_status = "on_track"
    complaint.reassignment_requested = False
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=user.id,
            status=complaint.status,
            note=f"Complaint accepted by {user.full_name} for field action.",
            created_at=now,
        )
    )
    create_notification(
        user_id=complaint.citizen_id,
        complaint_id=complaint.id,
        event_type="acknowledged",
        alert_level="info",
        title=f"Complaint {complaint.tracking_code} Acknowledged & In Progress",
        message=f"Officer {user.full_name} acknowledged your complaint and started field action.",
        responsible_name=user.full_name,
        deadline_at=complaint.sla_deadline_at,
    )
    record_audit_log(
        action="officer_accepted_complaint",
        entity_type="complaint",
        entity_id=complaint.tracking_code,
        actor_user_id=user.id,
    )
    db.session.commit()
    return jsonify({"message": "Complaint accepted.", "complaint": complaint.to_dict(include_details=True)})


@complaints_bp.post("/complaints/<identifier>/request-reassignment")
@role_required("officer")
def officer_request_reassignment(identifier: str):
    """Allow an officer to request reassignment from their regional administrator."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403

    body = request.get_json(silent=True) or {}
    reason = (body.get("reason") or "").strip()
    if len(reason) < 5:
        return jsonify({"error": "Please provide a brief reason for reassignment (min 5 characters)."}), 400

    complaint.reassignment_requested = True
    complaint.reassignment_request_reason = reason[:500]
    db.session.add(
        ComplaintStatusHistory(
            complaint_id=complaint.id,
            changed_by_user_id=user.id,
            status=complaint.status,
            note=f"Officer {user.full_name} requested reassignment: {reason[:220]}",
        )
    )
    notify_admins(
        complaint_id=complaint.id,
        municipality_id=complaint.municipality_id,
        event_type="reassignment_request",
        title=f"Reassignment Requested: {complaint.tracking_code}",
        message=f"{user.full_name} requested reassignment: {reason[:200]}",
    )
    db.session.commit()
    return jsonify({"message": "Reassignment request sent to regional administrator.", "complaint": complaint.to_dict(include_details=True)})


@complaints_bp.post("/complaints/<identifier>/feedback")
@jwt_required()
def submit_feedback_route(identifier: str):
    """Allow owning citizen to verify resolution and submit a rating/comment."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if complaint.citizen_id != user.id:
        return jsonify({"error": "You can only submit feedback for your own complaints."}), 403
    if complaint.status != "resolved":
        return jsonify({"error": "Feedback can be submitted only after a complaint is resolved."}), 400

    payload = feedback_schema.load(request.get_json(silent=True) or {})
    fb = submit_complaint_feedback(
        complaint,
        citizen=user,
        rating=payload["rating"],
        is_resolved_confirmed=payload["is_resolved_confirmed"],
        comment=payload.get("comment"),
    )
    return jsonify(
        {
            "message": "Thank you for your feedback.",
            "feedback": fb.to_dict(),
            "complaint": complaint.to_dict(include_details=True),
        }
    )


@complaints_bp.get("/complaints/<identifier>/verifications")
@jwt_required()
def get_verification_history(identifier: str):
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if user.role == "citizen" and complaint.citizen_id != user.id:
        return jsonify({"error": "Access denied."}), 403
    if not _officer_can_manage(user, complaint):
        return jsonify({"error": "Complaint belongs to another department."}), 403

    return jsonify(
        {
            "tracking_code": complaint.tracking_code,
            "verifications": [v.to_dict() for v in complaint.verifications],
        }
    )


@complaints_bp.post("/complaints/<identifier>/reverify")
@role_required("admin", "officer")
def reverify_complaint(identifier: str):
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if not _officer_can_manage(user, complaint):
        return jsonify({"error": "You are only authorized to manage complaints assigned to your department."}), 403

    verification = verify_complaint(
        complaint,
        actor_user_id=user.id,
        update_status=False,
        note_prefix="Manual AI re-verification completed",
    )
    return jsonify(
        {
            "message": "AI re-verification completed.",
            "verification": verification.to_dict(),
            "complaint": complaint.to_dict(include_details=True),
        }
    )


@complaints_bp.get("/admin/complaints/<identifier>/recommended-officers")
@role_required("admin")
def get_recommended_officers(identifier: str):
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    return jsonify(recommend_officers_for_complaint(complaint))


@complaints_bp.patch("/admin/complaints/<identifier>/assign")
@role_required("admin")
def assign_complaint(identifier: str):
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    ok, msg = can_user_access_complaint(user, complaint)
    if not ok:
        return jsonify({"error": msg}), 403

    payload = assign_schema.load(request.get_json(silent=True) or {})
    department = db.session.get(Department, payload["department_id"])
    if not department or not department.is_active:
        return jsonify({"error": "Department not found or inactive."}), 404
    if complaint.municipality_id and department.municipality_id and department.municipality_id != complaint.municipality_id:
        return jsonify({"error": "Cannot assign a complaint to a department in a different municipality."}), 400

    assigned_officer = None
    officer_id = payload.get("assigned_officer_id")
    if officer_id is not None:
        assigned_officer = db.session.get(User, officer_id)
        if not assigned_officer or assigned_officer.role != "officer":
            return jsonify({"error": "Selected staff member not found."}), 404
        if not assigned_officer.is_active:
            return jsonify({"error": "Selected staff member account is inactive."}), 400
        if (
            complaint.municipality_id
            and assigned_officer.municipality_id
            and assigned_officer.municipality_id != complaint.municipality_id
        ):
            return jsonify({"error": "Selected officer belongs to a different municipality."}), 400
        if (
            assigned_officer.department_id is not None
            and assigned_officer.department_id != department.id
        ):
            return (
                jsonify({"error": "Selected staff member belongs to a different department."}),
                400,
            )

    updated = assign_department_to_complaint(
        complaint,
        department=department,
        actor=user,
        assigned_officer=assigned_officer,
        priority=payload.get("priority"),
        note=payload.get("note"),
    )
    message = (
        f"Complaint assigned to {department.name} ({assigned_officer.full_name})."
        if assigned_officer
        else f"Complaint assigned to {department.name}."
    )
    return jsonify(
        {
            "message": message,
            "complaint": updated.to_dict(include_details=True),
        }
    )


@complaints_bp.patch("/admin/complaints/<identifier>/status")
@role_required("admin", "officer")
def change_complaint_status(identifier: str):
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if not _officer_can_manage(user, complaint):
        return (
            jsonify(
                {"error": "You are only authorized to update complaints assigned to your department."}
            ),
            403,
        )

    if request.content_type and "multipart/form-data" in request.content_type:
        raw_data = request.form.to_dict()
        resolution_files = _collect_image_files(
            ("resolution_images", "resolution_image", "photo")
        )
    else:
        raw_data = request.get_json(silent=True) or {}
        resolution_files = []

    max_images = max(1, get_setting_int("max_images_per_complaint", 5))
    if len(resolution_files) > max_images:
        return (
            jsonify({"error": f"You can upload at most {max_images} resolution photographs."}),
            400,
        )

    payload = status_schema.load(raw_data)

    resolution_metas = []
    for file_storage in resolution_files:
        try:
            meta = save_validated_image(file_storage)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        resolution_metas.append(meta)

    # Officers must provide supporting evidence photo & resolution/action remarks when resolving
    if user.role == "officer" and payload["status"] == "resolved":
        has_existing_res_photo = bool(
            complaint.resolution_image_path
            or any(img.image_type == "resolution" for img in complaint.images)
        )
        if not resolution_metas and not has_existing_res_photo:
            return (
                jsonify(
                    {
                        "error": "Officers must upload at least one resolution photograph before marking a complaint as resolved."
                    }
                ),
                400,
            )
        has_remarks = bool(
            (payload.get("resolution_notes") or "").strip()
            or (payload.get("note") or "").strip()
            or (payload.get("inspection_notes") or "").strip()
        )
        if not has_remarks:
            return (
                jsonify(
                    {
                        "error": "Please provide resolution details or action remarks before marking the complaint as resolved."
                    }
                ),
                400,
            )

    updated = update_complaint_status(
        complaint,
        new_status=payload["status"],
        actor=user,
        note=payload.get("note"),
        inspection_notes=payload.get("inspection_notes"),
        resolution_notes=payload.get("resolution_notes"),
        resolution_images_meta=resolution_metas,
    )
    return jsonify(
        {
            "message": "Complaint status updated.",
            "complaint": updated.to_dict(include_details=True),
        }
    )


@uploads_bp.get("/uploads/complaints/<path:filename>")
@jwt_required()
def serve_complaint_upload(filename: str):
    """Protected image serving: only owner citizen, authorized dept officer, or admin."""
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required."}), 401

    safe_name = filename.split("/")[-1].split("\\")[-1]
    img_record = ComplaintImage.query.filter_by(stored_filename=safe_name).first()
    complaint = img_record.complaint if img_record else None
    if complaint is None:
        complaint = Complaint.query.filter(
            (Complaint.image_path == safe_name)
            | (Complaint.resolution_image_path == safe_name)
        ).first()

    if complaint is None:
        return jsonify({"error": "Image not found."}), 404

    if user.role == "citizen" and complaint.citizen_id != user.id:
        return jsonify({"error": "You are not authorized to view this image."}), 403
    if not _officer_can_manage(user, complaint):
        return jsonify({"error": "Image belongs to a complaint outside your department."}), 403

    return send_from_directory(current_app.config["UPLOAD_FOLDER"], safe_name)
