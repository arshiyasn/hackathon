"""Public, citizen, and admin database-driven analytics routes."""

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.services.analytics_service import (
    get_admin_dashboard,
    get_citizen_dashboard,
    get_public_stats,
)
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
    return jsonify(get_admin_dashboard())
