"""In-app notifications API routes."""

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.extensions import db
from app.models import Notification
from app.utils.decorators import get_current_user

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.get("")
@jwt_required()
def list_notifications():
    user = get_current_user()
    if not user:
        return jsonify({"error": "User not found."}), 404
    items = (
        Notification.query.filter_by(user_id=user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    return jsonify(
        {
            "notifications": [n.to_dict() for n in items],
            "unread_count": unread_count,
        }
    )


@notifications_bp.patch("/<int:notification_id>/read")
@jwt_required()
def mark_notification_read(notification_id: int):
    user = get_current_user()
    notif = db.session.get(Notification, notification_id)
    if not notif or notif.user_id != user.id:
        return jsonify({"error": "Notification not found."}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({"message": "Notification marked as read.", "notification": notif.to_dict()})


@notifications_bp.patch("/read-all")
@jwt_required()
def mark_all_notifications_read():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"message": "All notifications marked as read."})
