"""Safe complaint image upload helpers."""

import hashlib
import os
import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

MIME_BY_FORMAT = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


def allowed_file(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config.get("ALLOWED_EXTENSIONS", {"jpg", "jpeg", "png", "webp"})


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def save_validated_image(file_storage: FileStorage) -> dict:
    """Validate and save an uploaded image file safely with SHA-256 metadata.

    Returns dict with stored_filename, abs_path, original_filename, mime_type,
    file_size_bytes, sha256_hash.
    Raises ValueError on invalid file type or corrupted image content.
    """
    raw_name = file_storage.filename or ""
    original = secure_filename(raw_name)
    if not allowed_file(original):
        raise ValueError("Unsupported file type. Upload a JPG, JPEG, PNG, or WEBP image.")

    ext = original.rsplit(".", 1)[1].lower()
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    destination = upload_dir / stored_name
    file_storage.save(str(destination))

    allowed_formats = {"JPEG", "PNG", "WEBP"}
    try:
        with Image.open(destination) as img:
            actual_format = (img.format or "").upper()
            img.verify()
        if actual_format not in allowed_formats:
            raise ValueError("Unsupported image format. Upload a JPG, PNG, or WEBP image.")
    except ValueError:
        if destination.exists():
            os.remove(destination)
        raise
    except (UnidentifiedImageError, OSError) as exc:
        if destination.exists():
            os.remove(destination)
        raise ValueError("Uploaded file is not a valid image.") from exc

    file_size = destination.stat().st_size
    if file_size == 0:
        os.remove(destination)
        raise ValueError("Uploaded image file is empty.")

    return {
        "stored_filename": stored_name,
        "abs_path": str(destination),
        "original_filename": original[:255],
        "mime_type": MIME_BY_FORMAT.get(actual_format, "application/octet-stream"),
        "file_size_bytes": file_size,
        "sha256_hash": compute_sha256(destination),
    }


def save_complaint_image(file_storage: FileStorage) -> tuple[str, str]:
    """Backwards-compatible helper returning (stored_filename, absolute_path)."""
    meta = save_validated_image(file_storage)
    return meta["stored_filename"], meta["abs_path"]


def resolve_upload_path(stored_name: str | None) -> str | None:
    """Safely resolve a stored upload filename inside UPLOAD_FOLDER."""
    if not stored_name:
        return None
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    candidate = (upload_dir / os.path.basename(stored_name)).resolve()
    if upload_dir not in candidate.parents:
        return None
    return str(candidate)
