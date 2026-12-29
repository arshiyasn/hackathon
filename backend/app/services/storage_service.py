"""Backend file storage monitoring, deduplication metrics, and safe cleanup."""

from collections import defaultdict
from pathlib import Path

from flask import current_app

from app.extensions import db
from app.models import Complaint, ComplaintImage, PlatformSetting


def _get_quota_mb() -> float:
    setting = PlatformSetting.query.filter_by(key="storage_quota_mb").first()
    if setting:
        try:
            return max(10.0, float(setting.value))
        except ValueError:
            pass
    return 500.0


def get_storage_statistics() -> dict:
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    disk_files = [
        f for f in upload_dir.iterdir() if f.is_file() and f.name != ".gitkeep"
    ]
    disk_bytes = sum(f.stat().st_size for f in disk_files)

    # Track all filenames legitimately referenced in DB (both ComplaintImage & legacy Complaint cols)
    referenced_names: set[str] = set()
    for (name,) in db.session.query(ComplaintImage.stored_filename).all():
        if name:
            referenced_names.add(Path(name).name)
    for img_p, res_p in db.session.query(Complaint.image_path, Complaint.resolution_image_path).all():
        if img_p:
            referenced_names.add(Path(img_p).name)
        if res_p:
            referenced_names.add(Path(res_p).name)

    orphaned_files = [
        {"filename": f.name, "size_bytes": f.stat().st_size}
        for f in disk_files
        if f.name not in referenced_names
    ]

    db_images = ComplaintImage.query.all()
    by_type = defaultdict(lambda: {"count": 0, "bytes": 0})
    by_category = defaultdict(lambda: {"count": 0, "bytes": 0})
    hash_counts = defaultdict(int)
    hash_sizes = {}
    for img in db_images:
        by_type[img.image_type]["count"] += 1
        by_type[img.image_type]["bytes"] += img.file_size_bytes or 0
        cat = img.category_snapshot or "Uncategorized"
        by_category[cat]["count"] += 1
        by_category[cat]["bytes"] += img.file_size_bytes or 0
        if img.sha256_hash:
            hash_counts[img.sha256_hash] += 1
            hash_sizes[img.sha256_hash] = img.file_size_bytes or 0

    duplicate_refs = sum(max(0, c - 1) for c in hash_counts.values())
    duplicate_bytes = sum(max(0, c - 1) * hash_sizes[h] for h, c in hash_counts.items())

    quota_mb = _get_quota_mb()
    disk_mb = round(disk_bytes / (1024 * 1024), 3)
    usage_percent = round(min(100.0, (disk_mb / quota_mb) * 100.0), 2) if quota_mb else 0.0

    return {
        "storage_directory": str(upload_dir),
        "storage_backend": "local_filesystem (cloud-object-storage-ready interface)",
        "total_disk_files": len(disk_files),
        "total_db_image_records": len(db_images),
        "total_bytes": disk_bytes,
        "total_mb": disk_mb,
        "quota_mb": quota_mb,
        "usage_percent": usage_percent,
        "by_type": dict(by_type),
        "by_category": [
            {"category": k, "count": v["count"], "bytes": v["bytes"]}
            for k, v in sorted(by_category.items(), key=lambda item: item[1]["bytes"], reverse=True)
        ],
        "duplicate_file_references": duplicate_refs,
        "potential_duplicate_bytes": duplicate_bytes,
        "orphaned_files_count": len(orphaned_files),
        "orphaned_files": orphaned_files,
    }


def cleanup_orphaned_files() -> dict:
    """Safely remove files on disk that are NOT referenced by any DB record."""
    stats = get_storage_statistics()
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    removed = []
    reclaimed_bytes = 0
    for item in stats["orphaned_files"]:
        target = (upload_dir / Path(item["filename"]).name).resolve()
        if upload_dir in target.parents and target.is_file():
            size = target.stat().st_size
            target.unlink()
            removed.append(item["filename"])
            reclaimed_bytes += size
    return {
        "removed_count": len(removed),
        "removed_files": removed,
        "reclaimed_bytes": reclaimed_bytes,
    }
