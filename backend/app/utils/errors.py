"""Centralized JSON error handlers."""

from flask import jsonify
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException


def register_error_handlers(app) -> None:
    @app.errorhandler(ValidationError)
    def handle_validation_error(err):
        return jsonify({"error": "Validation failed.", "details": err.messages}), 400

    @app.errorhandler(413)
    def handle_payload_too_large(_err):
        limit_mb = app.config.get("MAX_CONTENT_LENGTH", 10 * 1024 * 1024) // (1024 * 1024)
        return jsonify({"error": f"Uploaded file exceeds the {limit_mb} MB limit."}), 413

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return jsonify({"error": err.description or err.name}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        app.logger.exception("Unhandled server exception: %s", err)
        return jsonify({"error": "An unexpected internal server error occurred."}), 500


def register_jwt_error_handlers(jwt_manager) -> None:
    """Return consistent JSON {\"error\": \"...\"} payloads for JWT failures."""

    @jwt_manager.expired_token_loader
    def handle_expired_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "Your session has expired. Please sign in again."}), 401

    @jwt_manager.invalid_token_loader
    def handle_invalid_token(_reason):
        return jsonify({"error": "Invalid authentication token."}), 401

    @jwt_manager.unauthorized_loader
    def handle_missing_token(_reason):
        return jsonify({"error": "Authentication token is required."}), 401

    @jwt_manager.revoked_token_loader
    def handle_revoked_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has been revoked."}), 401
