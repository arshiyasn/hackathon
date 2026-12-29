"""Multi-signal duplicate complaint detection (pHash + GPS + text similarity)."""

from app.ai.image_analyzer import hamming_distance_hex
from app.ai.nlp_classifier import text_cosine_similarity
from app.utils.geo import haversine_meters


def find_duplicate(
    *,
    phash: str | None,
    latitude: float,
    longitude: float,
    text: str,
    category: str,
    candidates: list[dict],
    max_hash_distance: int = 8,
    max_radius_meters: float = 150.0,
) -> dict:
    """Evaluate candidate complaints using image pHash, GPS distance, and text similarity.

    Each candidate dict should contain:
      id, tracking_code, category, title, description, image_phash, latitude, longitude
    """
    best_match = None
    best_score = 0.0
    best_signals = {}

    for cand in candidates:
        dist_m = haversine_meters(latitude, longitude, cand["latitude"], cand["longitude"])
        hash_dist = hamming_distance_hex(phash, cand.get("image_phash"))
        cand_text = f"{cand.get('title', '')} {cand.get('description', '')}"
        text_sim = text_cosine_similarity(text, cand_text)
        same_category = (cand.get("category") or "").lower() == (category or "").lower()

        # Weighted multi-signal score in [0, 1]
        img_signal = 0.0
        if hash_dist is not None:
            if hash_dist <= max_hash_distance:
                img_signal = 1.0 - (hash_dist / (max_hash_distance * 2.0))
            elif hash_dist <= 16:
                img_signal = 0.25

        geo_signal = 0.0
        if dist_m <= max_radius_meters:
            geo_signal = 1.0 - (dist_m / (max_radius_meters * 1.5))
        elif dist_m <= max_radius_meters * 2:
            geo_signal = 0.2

        cat_signal = 1.0 if same_category else 0.0

        # Combine signals depending on whether image hashes exist on both sides
        if hash_dist is not None:
            score = 0.45 * img_signal + 0.30 * geo_signal + 0.15 * text_sim + 0.10 * cat_signal
        else:
            score = 0.45 * geo_signal + 0.40 * text_sim + 0.15 * cat_signal

        score = round(min(1.0, score), 4)
        if score > best_score:
            best_score = score
            best_match = cand
            best_signals = {
                "distance_meters": round(dist_m, 1),
                "phash_distance": hash_dist,
                "text_similarity": text_sim,
                "same_category": same_category,
            }

    is_duplicate = False
    if best_match is not None:
        hash_d = best_signals.get("phash_distance")
        dist_m = best_signals.get("distance_meters", float("inf"))
        text_s = best_signals.get("text_similarity", 0.0)
        if hash_d is not None and hash_d <= max_hash_distance and dist_m <= max_radius_meters:
            is_duplicate = True
        elif best_score >= 0.72:
            is_duplicate = True
        elif dist_m <= max_radius_meters and text_s >= 0.65 and best_signals.get("same_category"):
            is_duplicate = True

    return {
        "is_duplicate": is_duplicate,
        "duplicate_of_complaint_id": best_match["id"] if is_duplicate and best_match else None,
        "duplicate_of_tracking_code": (
            best_match["tracking_code"] if is_duplicate and best_match else None
        ),
        "duplicate_score": best_score,
        "signals": best_signals,
    }
