"""Idempotent backfill for categories, settings, complaint_images, and assignments."""

import re
from pathlib import Path

from flask import current_app

from app.ai.constants import (
    CATEGORY_TO_DEPT_SLUG,
    CATEGORY_UPLOAD_GUIDELINES,
    CIVIC_CATEGORIES,
)
from app.extensions import db
from app.models import (
    Category,
    Complaint,
    ComplaintAssignment,
    ComplaintImage,
    Department,
    PlatformSetting,
)
from app.utils.file_upload import compute_sha256

DEFAULT_SETTINGS = [
    ("max_upload_mb", "10", "Maximum single image upload size in megabytes."),
    ("max_images_per_complaint", "5", "Maximum number of photographs allowed per complaint."),
    ("storage_quota_mb", "500", "Configured storage monitoring quota in megabytes."),
    ("ai_confidence_threshold", "0.65", "Minimum confidence score for automatic AI verification."),
    ("duplicate_radius_meters", "150", "GPS radius in meters for duplicate complaint matching."),
    ("duplicate_hash_distance", "8", "Maximum pHash Hamming distance for duplicate images."),
]


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def backfill_upgrade_data() -> dict:
    """Safely populate new tables without touching or deleting any existing records."""
    created_categories = 0
    for cat_name in CIVIC_CATEGORIES:
        slug = _slugify(cat_name)
        if not Category.query.filter((Category.name == cat_name) | (Category.slug == slug)).first():
            dept_slug = CATEGORY_TO_DEPT_SLUG.get(cat_name)
            dept = Department.query.filter_by(slug=dept_slug).first() if dept_slug else None
            db.session.add(
                Category(
                    name=cat_name,
                    slug=slug,
                    description=f"Municipal complaints related to {cat_name.lower()}.",
                    upload_guidelines=CATEGORY_UPLOAD_GUIDELINES.get(cat_name, ""),
                    default_department_id=dept.id if dept else None,
                    is_active=True,
                )
            )
            created_categories += 1

    created_settings = 0
    for key, value, desc in DEFAULT_SETTINGS:
        if not PlatformSetting.query.filter_by(key=key).first():
            db.session.add(PlatformSetting(key=key, value=value, description=desc))
            created_settings += 1

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    backfilled_images = 0
    backfilled_assignments = 0

    for c in Complaint.query.all():
        # Extract ward cleanly if blank
        if not c.ward and c.address_label:
            m = re.search(r"Ward\s*\d+(?:\s*-\s*[^,]+)?", c.address_label, flags=re.IGNORECASE)
            if m:
                c.ward = m.group(0).strip()[:120]

        for img_type, raw_path in (("evidence", c.image_path), ("resolution", c.resolution_image_path)):
            if not raw_path:
                continue
            fname = Path(raw_path).name
            exists = ComplaintImage.query.filter_by(
                complaint_id=c.id, stored_filename=fname, image_type=img_type
            ).first()
            if exists:
                continue
            disk_path = upload_dir / fname
            file_size = disk_path.stat().st_size if disk_path.is_file() else 0
            sha = compute_sha256(disk_path) if disk_path.is_file() else None
            ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else "jpg"
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}.get(
                ext, "image/jpeg"
            )
            db.session.add(
                ComplaintImage(
                    complaint_id=c.id,
                    image_type=img_type,
                    stored_filename=fname,
                    original_filename=fname,
                    mime_type=mime,
                    file_size_bytes=file_size,
                    sha256_hash=sha,
                    category_snapshot=c.category,
                    uploaded_by_user_id=c.citizen_id if img_type == "evidence" else c.assigned_officer_id,
                )
            )
            backfilled_images += 1

        if (c.department_id or c.assigned_officer_id) and not ComplaintAssignment.query.filter_by(
            complaint_id=c.id
        ).first():
            db.session.add(
                ComplaintAssignment(
                    complaint_id=c.id,
                    department_id=c.department_id,
                    officer_id=c.assigned_officer_id,
                    note="Backfilled from existing complaint assignment.",
                    is_active=True,
                )
            )
            backfilled_assignments += 1

    db.session.commit()
    from app.services.sla_service import backfill_sla_deadlines

    sla_stats = backfill_sla_deadlines()
    return {
        "created_categories": created_categories,
        "created_settings": created_settings,
        "backfilled_images": backfilled_images,
        "backfilled_assignments": backfilled_assignments,
        "sla": sla_stats,
    }
