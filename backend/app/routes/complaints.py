"""Complaint CRUD, protected map GeoJSON, multi-photo uploads, withdrawal, feedback & geocoding."""

import json
import urllib.parse
import urllib.request

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from flask_jwt_extended import jwt_required

from app.extensions import db
from app.models import Category, Complaint, ComplaintImage, Department, User
from app.schemas.complaint_schema import (
    ComplaintAssignSchema,
    ComplaintCreateSchema,
    ComplaintPriorityOverrideSchema,
    ComplaintReopenSchema,
    ComplaintStatusUpdateSchema,
    ComplaintWithdrawSchema,
    FeedbackCreateSchema,
)
from app.services.ai_assistant import (
    assist_complaint_draft,
    find_similar_complaints_pre_submit,
)
from app.services.ai_recommender import recommend_officers_for_complaint
from app.services.ai_service import verify_complaint
from app.services.analytics_service import build_geojson_collection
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
    """Restrict department-assigned officers strictly to complaints in their department."""
    if user.role != "officer":
        return True
    if user.department_id is None:
        return True
    return complaint.department_id == user.department_id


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
    query = apply_complaint_filters(Complaint.query, user=user, filters=request.args)
    complaints = query.order_by(Complaint.created_at.desc()).limit(500).all()
    return jsonify(build_geojson_collection(complaints))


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

    payload = create_schema.load(raw_data)

    uploaded_metas = []
    seen_hashes = set()
    for file_storage in image_files:
        try:
            meta = save_validated_image(file_storage)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        # Avoid duplicate identical image uploads within the same complaint
        if meta["sha256_hash"] in seen_hashes:
            continue
        seen_hashes.add(meta["sha256_hash"])
        uploaded_metas.append(meta)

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

    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 20, type=int)))

    query = apply_complaint_filters(Complaint.query, user=user, filters=request.args)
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
    """Allow administrator to override AI/rule-based priority with mandatory reason."""
    user = get_current_user()
    complaint = get_complaint_by_identifier(identifier)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404

    payload = priority_override_schema.load(request.get_json(silent=True) or {})
    updated = override_complaint_priority(
        complaint,
        actor=user,
        new_priority=payload["priority"],
        reason=payload["reason"],
    )
    return jsonify(
        {
            "message": f"Priority updated to {updated.priority}.",
            "complaint": updated.to_dict(include_details=True),
        }
    )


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

    payload = assign_schema.load(request.get_json(silent=True) or {})
    department = db.session.get(Department, payload["department_id"])
    if not department or not department.is_active:
        return jsonify({"error": "Department not found or inactive."}), 404

    assigned_officer = None
    officer_id = payload.get("assigned_officer_id")
    if officer_id is not None:
        assigned_officer = db.session.get(User, officer_id)
        if not assigned_officer or assigned_officer.role != "officer":
            return jsonify({"error": "Selected staff member not found."}), 404
        if not assigned_officer.is_active:
            return jsonify({"error": "Selected staff member account is inactive."}), 400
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
