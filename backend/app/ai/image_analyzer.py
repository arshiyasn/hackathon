"""Image quality, perceptual hashing, and lightweight visual analysis."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageStat

try:
    import imagehash
except ImportError:  # pragma: no cover - fallback when imagehash is missing
    imagehash = None


def _compute_dhash_fallback(img: Image.Image, hash_size: int = 8) -> str:
    """Pure-Pillow/numpy difference hash fallback (16-hex-char 64-bit hash)."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = "".join("1" if val else "0" for val in diff.flatten())
    return f"{int(bits, 2):0{hash_size * hash_size // 4}x}"


def hamming_distance_hex(hash_a: str | None, hash_b: str | None) -> int | None:
    """Compute bit-level Hamming distance between two hex hashes."""
    if not hash_a or not hash_b:
        return None
    try:
        int_a = int(hash_a, 16)
        int_b = int(hash_b, 16)
    except ValueError:
        return None
    return (int_a ^ int_b).bit_count()


def analyze_image(image_path: str | None) -> dict:
    """Analyze resolution, brightness, blur variance, color stats, and pHash."""
    if not image_path or not Path(image_path).is_file():
        return {
            "has_image": False,
            "phash": None,
            "quality_score": 0.0,
            "width": 0,
            "height": 0,
            "issues": ["No image attached."],
        }

    issues: list[str] = []
    with Image.open(image_path) as raw_img:
        rgb = raw_img.convert("RGB")
        width, height = rgb.size
        gray = rgb.convert("L")

        # Perceptual hash for duplicate detection
        if imagehash is not None:
            phash = str(imagehash.phash(rgb))
        else:
            phash = _compute_dhash_fallback(rgb)

        # Brightness check (0..255)
        stat = ImageStat.Stat(gray)
        brightness = float(stat.mean[0])
        contrast = float(stat.stddev[0])

        # Sharpness estimate via Laplacian variance (numpy)
        arr = np.asarray(gray.resize((min(width, 512), min(height, 512))), dtype=np.float32)
        if arr.shape[0] >= 3 and arr.shape[1] >= 3:
            laplacian = (
                -4.0 * arr[1:-1, 1:-1]
                + arr[:-2, 1:-1]
                + arr[2:, 1:-1]
                + arr[1:-1, :-2]
                + arr[1:-1, 2:]
            )
            sharpness = float(np.var(laplacian))
        else:
            sharpness = 0.0

        # Score quality in [0.0, 1.0]
        score = 1.0
        if width < 200 or height < 200:
            score -= 0.35
            issues.append("Low image resolution (smaller than 200x200).")
        if brightness < 35:
            score -= 0.25
            issues.append("Image is very dark; key details may be hidden.")
        elif brightness > 235:
            score -= 0.20
            issues.append("Image appears overexposed.")
        if contrast < 12:
            score -= 0.25
            issues.append("Image has very low contrast (possibly blank or uniform).")
        if sharpness < 18:
            score -= 0.20
            issues.append("Image appears blurry.")
        aspect_ratio = max(width / max(height, 1), height / max(width, 1))
        if aspect_ratio > 3.5:
            score -= 0.15
            issues.append("Unusual extreme aspect ratio; photo may be a cropped banner or screenshot.")

        rgb_stat = ImageStat.Stat(rgb)
        mean_rgb = [round(float(c), 1) for c in rgb_stat.mean]
        stddev_rgb = [round(float(c), 1) for c in rgb_stat.stddev]
        if max(stddev_rgb) < 8:
            score -= 0.30
            issues.append("Image appears nearly uniform/solid color and may not depict a real scene.")

        return {
            "has_image": True,
            "phash": phash,
            "quality_score": round(max(0.05, min(1.0, score)), 4),
            "width": width,
            "height": height,
            "aspect_ratio": round(aspect_ratio, 2),
            "brightness": round(brightness, 2),
            "contrast": round(contrast, 2),
            "sharpness": round(sharpness, 2),
            "mean_rgb": mean_rgb,
            "issues": issues,
            "content_model_status": "quality_and_phash_only (enable CLIP for semantic object matching)",
            "hash_backend": "imagehash_phash" if imagehash is not None else "dhash_numpy_fallback",
        }
