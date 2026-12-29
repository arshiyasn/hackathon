"""Public, citizen, and region-scoped admin database-driven analytics routes."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from app.services.analytics_service import (
    get_admin_dashboard,
    get_citizen_dashboard,
    get_public_stats,
)
from app.services.region_service import resolve_admin_active_municipality_id
from app.utils.decorators import get_current_user, role_required

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")


@analytics_bp.get("/public/stats")
def public_stats():
    return jsonify(get_public_stats())


@analytics_bp.get("/dashboard/citizen")
@jwt_required()
def citizen_dashboard():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found."}), 404
    return jsonify(get_citizen_dashboard(user.id))


@analytics_bp.get("/admin/dashboard")
@role_required("admin", "officer")
def admin_dashboard():
    user = get_current_user()
    req_muni = request.args.get("municipality_id") or request.headers.get("X-Active-Region-Id")
    if user.role == "officer":
        muni_id = user.municipality_id
    else:
        muni_id, err = resolve_admin_active_municipality_id(user, req_muni)
        if err:
            return jsonify({"error": err}), 403
    return jsonify(get_admin_dashboard(municipality_id=muni_id, user=user))
