"""AI verification service persisting verification history."""

from flask import current_app

from app.ai.verifier import CivicFixVerifier
from app.extensions import db
from app.models import AIVerification, Complaint, ComplaintStatusHistory
from app.utils.file_upload import resolve_upload_path

_verifier_singleton: CivicFixVerifier | None = None


def get_verifier() -> CivicFixVerifier:
    global _verifier_singleton
    if _verifier_singleton is None:
        _verifier_singleton = CivicFixVerifier()
    return _verifier_singleton


def verify_complaint(
    complaint: Complaint,
    *,
    actor_user_id: int | None = None,
    update_status: bool = True,
    note_prefix: str = "AI verification completed",
) -> AIVerification:
    """Run AI verification on a complaint and append an AIVerification history record."""
    verifier = get_verifier()
    abs_image_path = resolve_upload_path(complaint.image_path)

    recent_candidates_rows = (
        Complaint.query.filter(
            Complaint.id != complaint.id,
            Complaint.status != "rejected",
        )
        .order_by(Complaint.created_at.desc())
        .limit(200)
        .all()
    )
    candidates = [
        {
            "id": row.id,
            "tracking_code": row.tracking_code,
            "category": row.category,
            "title": row.title,
            "description": row.description,
            "image_phash": row.image_phash,
            "latitude": float(row.latitude),
            "longitude": float(row.longitude),
        }
        for row in recent_candidates_rows
    ]

    result = verifier.verify(
        category=complaint.category,
        title=complaint.title,
        description=complaint.description,
        latitude=float(complaint.latitude),
        longitude=float(complaint.longitude),
        image_path=abs_image_path,
        existing_candidates=candidates,
        confidence_threshold=current_app.config.get("AI_CONFIDENCE_THRESHOLD", 0.65),
        max_hash_distance=current_app.config.get("AI_DUPLICATE_HASH_DISTANCE", 8),
        max_radius_meters=current_app.config.get("AI_DUPLICATE_RADIUS_METERS", 150.0),
    )

    if result.get("phash"):
        complaint.image_phash = result["phash"]
    # Always store AI recommendation transparently WITHOUT overriding admin's final priority
    if result.get("suggested_priority"):
        complaint.ai_recommended_priority = result["suggested_priority"]

    verification = AIVerification(
        complaint_id=complaint.id,
        engine_mode=result["engine_mode"],
        is_verified=result["is_verified"],
        confidence_score=result["confidence_score"],
        detected_category=result["detected_category"],
        nlp_predicted_category=result["nlp_predicted_category"],
        nlp_confidence=result["nlp_confidence"],
        clip_predicted_category=result["clip_predicted_category"],
        clip_confidence=result["clip_confidence"],
        text_image_match=result["text_image_match"],
        is_duplicate=result["is_duplicate"],
        duplicate_of_complaint_id=result["duplicate_of_complaint_id"],
        duplicate_score=result["duplicate_score"],
        image_quality_score=result["image_quality_score"],
        suggested_priority=result["suggested_priority"],
        analysis_details=result["analysis_details"],
    )
    db.session.add(verification)

    if update_status and complaint.status in ("submitted", "ai_verified", "pending_review"):
        new_status = "ai_verified" if result["is_verified"] else "pending_review"
        complaint.status = new_status
        pct = round(result["confidence_score"] * 100)
        summary = (
            f"{note_prefix}: verified ({pct}% confidence)."
            if result["is_verified"]
            else f"{note_prefix}: flagged for manual review ({pct}% confidence)."
        )
        if result["is_duplicate"]:
            summary += " Potential duplicate detected."
        db.session.add(
            ComplaintStatusHistory(
                complaint_id=complaint.id,
                changed_by_user_id=actor_user_id,
                status=new_status,
                note=summary,
            )
        )

    db.session.commit()
    return verification
