"""Unified CivicFix AI verification orchestrator."""

from app.ai.clip_classifier import CLIPClassifier
from app.ai.constants import normalize_category
from app.ai.duplicate_detector import find_duplicate
from app.ai.image_analyzer import analyze_image
from app.ai.nlp_classifier import CivicNLPClassifier


class CivicFixVerifier:
    """Runs image quality, optional CLIP classification, TF-IDF NLP, and duplicate checks."""

    def __init__(self, enable_clip: bool | None = None):
        self.nlp = CivicNLPClassifier()
        self.clip = CLIPClassifier(enabled=enable_clip)

    def verify(
        self,
        *,
        category: str,
        title: str,
        description: str,
        latitude: float,
        longitude: float,
        image_path: str | None = None,
        existing_candidates: list[dict] | None = None,
        confidence_threshold: float = 0.65,
        max_hash_distance: int = 8,
        max_radius_meters: float = 150.0,
    ) -> dict:
        canonical_category = normalize_category(category)
        combined_text = f"{title} {description}".strip()

        image_info = analyze_image(image_path)
        nlp_result = self.nlp.predict(combined_text)
        clip_result = self.clip.predict(image_path)
        dup_result = find_duplicate(
            phash=image_info.get("phash"),
            latitude=latitude,
            longitude=longitude,
            text=combined_text,
            category=canonical_category,
            candidates=existing_candidates or [],
            max_hash_distance=max_hash_distance,
            max_radius_meters=max_radius_meters,
        )

        # Determine text/image/category alignment
        nlp_matches_user = nlp_result["predicted_category"] == canonical_category
        if clip_result["available"]:
            clip_matches_user = clip_result["predicted_category"] == canonical_category
            text_image_match = clip_matches_user and nlp_matches_user
            detected_category = (
                clip_result["predicted_category"]
                if (clip_result["confidence"] or 0.0) >= nlp_result["confidence"]
                else nlp_result["predicted_category"]
            )
            engine_mode = f"clip+{nlp_result['backend']}"
        else:
            clip_matches_user = None
            text_image_match = (
                image_info["has_image"]
                and image_info["quality_score"] >= 0.45
                and nlp_result["is_meaningful"]
                and nlp_matches_user
            )
            detected_category = nlp_result["predicted_category"]
            engine_mode = f"hybrid_cv+{nlp_result['backend']}"

        # Compute composite verification confidence
        components: list[tuple[float, float]] = []
        components.append((0.40, nlp_result["confidence"]))
        if image_info["has_image"]:
            components.append((0.25, image_info["quality_score"]))
        if clip_result["available"] and clip_result["confidence"] is not None:
            components.append((0.35, clip_result["confidence"]))
        else:
            alignment_score = 0.90 if nlp_matches_user else 0.35
            if not nlp_result["is_meaningful"]:
                alignment_score = 0.15
            components.append((0.35, alignment_score))

        total_w = sum(w for w, _v in components) or 1.0
        confidence = sum(w * v for w, v in components) / total_w

        # Slight bonus when NLP matches user-selected category and image is clear
        if nlp_matches_user and image_info["has_image"] and image_info["quality_score"] >= 0.7:
            confidence = min(0.98, confidence + 0.08)

        # Penalize duplicates and low-quality / gibberish submissions
        if dup_result["is_duplicate"]:
            confidence = min(confidence, 0.40)
        if not nlp_result["is_meaningful"]:
            confidence = min(confidence, 0.30)

        confidence = round(max(0.0, min(1.0, confidence)), 4)

        is_verified = (
            confidence >= confidence_threshold
            and not dup_result["is_duplicate"]
            and nlp_result["is_meaningful"]
            and (not image_info["has_image"] or image_info["quality_score"] >= 0.45)
        )

        # Human-readable summary message for UI & audit history
        notes: list[str] = []
        if dup_result["is_duplicate"]:
            notes.append(
                f"Potential duplicate of {dup_result['duplicate_of_tracking_code']}."
            )
        if not nlp_result["is_meaningful"]:
            notes.append("Description lacks sufficient meaningful civic details.")
        if not nlp_matches_user:
            notes.append(
                f"Text resembles '{nlp_result['predicted_category']}' more than '{canonical_category}'."
            )
        notes.extend(image_info.get("issues", []))
        if not notes and is_verified:
            notes.append("Image quality and description are consistent and ready for review.")

        # Evidence-grounded safety hazard indicators (only matched directly from submitted text)
        lowered_text = combined_text.lower()
        hazard_rules = [
            ("exposed wire", "Exposed electrical wiring reported — high electrocution risk"),
            ("live wire", "Live electrical wire reported — immediate safety hazard"),
            ("short circuit", "Electrical short circuit / spark hazard reported"),
            ("sparking", "Electrical sparking reported"),
            ("open manhole", "Open/uncovered manhole reported — severe fall hazard"),
            ("broken manhole", "Broken manhole cover reported — pedestrian/traffic risk"),
            ("cave-in", "Road cave-in / collapse reported — traffic safety risk"),
            ("deep pothole", "Deep pothole reported — two-wheeler/vehicle accident risk"),
            ("flooding", "Active flooding/waterlogging reported"),
            ("sewage overflow", "Sewage overflow reported — public health hazard"),
            ("fire", "Fire or smoke hazard mentioned in complaint"),
            ("fallen pole", "Fallen pole or hanging cable reported"),
            ("collapsed", "Structural collapse mentioned in description"),
        ]
        safety_indicators = [
            label for phrase, label in hazard_rules if phrase in lowered_text
        ]
        detected_observations = []
        if image_info["has_image"]:
            w, h = image_info.get("width") or 0, image_info.get("height") or 0
            detected_observations.append(
                f"Photograph submitted ({w}x{h}px, quality score {round(image_info['quality_score'] * 100)}%)."
            )
            if image_info.get("issues"):
                detected_observations.extend(image_info["issues"])
        else:
            detected_observations.append("No photograph attached; assessment relies on submitted text and location.")
        detected_observations.append(
            f"Text analysis predicts '{nlp_result['predicted_category']}' ({round(nlp_result['confidence'] * 100)}% NLP confidence)."
        )
        if safety_indicators:
            detected_observations.append(
                f"{len(safety_indicators)} safety hazard indicator(s) detected in description."
            )

        # Normalize AI recommendation to Normal / High / Urgent without fabricating danger
        raw_suggested = (nlp_result.get("suggested_priority") or "medium").lower()
        if safety_indicators or raw_suggested in ("critical", "urgent"):
            ai_recommended_priority = "urgent"
            recommendation_reason = (
                f"Recommended Urgent due to evidence-backed safety indicator(s): {'; '.join(safety_indicators[:2])}."
                if safety_indicators
                else "Recommended Urgent based on high-severity keywords in the submitted description."
            )
        elif raw_suggested == "high":
            ai_recommended_priority = "high"
            recommendation_reason = "Recommended High based on significant damage/disruption terms in the submitted complaint."
        else:
            ai_recommended_priority = "normal"
            recommendation_reason = "Recommended Normal — no urgent safety hazards were identified from the submitted evidence."

        if dup_result["is_duplicate"]:
            verification_status = "potential_duplicate"
        elif is_verified:
            verification_status = "verified"
        else:
            verification_status = "manual_review_required"

        return {
            "engine_mode": engine_mode,
            "is_verified": bool(is_verified),
            "verification_status": verification_status,
            "confidence_score": confidence,
            "detected_category": detected_category,
            "nlp_predicted_category": nlp_result["predicted_category"],
            "nlp_confidence": nlp_result["confidence"],
            "clip_predicted_category": clip_result["predicted_category"],
            "clip_confidence": clip_result["confidence"],
            "text_image_match": bool(text_image_match),
            "is_duplicate": bool(dup_result["is_duplicate"]),
            "duplicate_of_complaint_id": dup_result["duplicate_of_complaint_id"],
            "duplicate_score": dup_result["duplicate_score"],
            "image_quality_score": image_info["quality_score"],
            "suggested_priority": ai_recommended_priority,
            "ai_recommended_priority": ai_recommended_priority,
            "recommendation_reason": recommendation_reason,
            "detected_observations": detected_observations,
            "safety_indicators": safety_indicators,
            "phash": image_info.get("phash"),
            "analysis_details": {
                "summary_notes": notes,
                "recommendation_reason": recommendation_reason,
                "detected_observations": detected_observations,
                "safety_indicators": safety_indicators,
                "verification_status": verification_status,
                "ai_recommended_priority": ai_recommended_priority,
                "image": {k: v for k, v in image_info.items() if k != "phash"},
                "nlp": nlp_result,
                "clip": clip_result,
                "duplicate": dup_result,
                "category_matches_nlp": nlp_matches_user,
                "category_matches_clip": clip_matches_user,
            },
        }
