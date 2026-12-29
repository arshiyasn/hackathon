"""AI Complaint Assistant, Pre-Submit Duplicate Lookup, and Smart Priority Scoring.

Transparently combines ML text classification (TF-IDF + LogReg) with deterministic
rule-based heuristics (Telugu/English cues, safety/impact weights, nearby reports).
"""

import re

from app.ai.constants import (
    CATEGORY_TO_DEPT_SLUG,
    CATEGORY_UPLOAD_GUIDELINES,
    CRITICAL_KEYWORDS,
    HIGH_KEYWORDS,
    URGENT_KEYWORDS,
)
from app.ai.duplicate_detector import haversine_meters
from app.ai.nlp_classifier import text_cosine_similarity
from app.models import Category, Complaint, Department, PlatformSetting
from app.services.ai_service import get_verifier

# Telugu-to-English civic keyword hints so Telugu voice/text descriptions assist cleanly
TELUGU_KEYWORD_HINTS: dict[str, tuple[str, str]] = {
    "చెత్త": ("garbage waste", "Garbage & Sanitation"),
    "దుర్వాసన": ("foul smell waste", "Garbage & Sanitation"),
    "గుంత": ("pothole road damage", "Roads & Potholes"),
    "రోడ్డు": ("damaged road", "Roads & Potholes"),
    "నీరు": ("water leak supply", "Water Supply"),
    "నీళ్ళు": ("water supply leak", "Water Supply"),
    "పైపు": ("water pipe leak", "Water Supply"),
    "లైటు": ("streetlight dark", "Electricity & Streetlights"),
    "వీధి దీపం": ("streetlight not working", "Electricity & Streetlights"),
    "కరెంట్": ("electric wire power hazard", "Electricity & Streetlights"),
    "డ్రైనేజ్": ("blocked drainage sewage", "Drainage & Sewage"),
    "మురుగు": ("sewage overflow", "Drainage & Sewage"),
    "మ్యాన్ హోల్": ("open manhole danger", "Drainage & Sewage"),
    "పార్కు": ("park bench playground", "Parks & Public Spaces"),
    "ప్రమాదం": ("accident danger urgent", "Roads & Potholes"),
}

SAFETY_KEYWORDS = {
    "accident", "danger", "unsafe", "hazard", "sparking", "live wire",
    "open manhole", "children", "school", "hospital", "elderly", "fatal",
    "disease", "dengue", "contaminated", "collapse", "flooding",
}

AFFECTED_RESIDENTS_KEYWORDS = {
    "entire", "whole", "colony", "ward", "street", "market", "bus stand",
    "junction", "school", "hospital", "hundreds", "many families", "all houses",
    "main road", "highway", "temple",
}

CATEGORY_RISK_WEIGHT = {
    "Electricity & Streetlights": 25,
    "Water Supply": 22,
    "Drainage & Sewage": 22,
    "Roads & Potholes": 18,
    "Garbage & Sanitation": 15,
    "Parks & Public Spaces": 10,
    "Other Civic Issues": 10,
}

EXTRA_INFO_PROMPTS = {
    "Garbage & Sanitation": "Mention how many days waste has accumulated and whether it blocks a footpath or road.",
    "Roads & Potholes": "Mention approximate pothole depth/size and whether two-wheelers or traffic are affected.",
    "Water Supply": "State whether drinking water is actively leaking or supply is completely disrupted, and since when.",
    "Electricity & Streetlights": "Mention the pole number if visible and keep a safe distance from any hanging/sparking wires.",
    "Drainage & Sewage": "Note whether sewage is entering homes/roads or if a manhole cover is open or broken.",
    "Parks & Public Spaces": "Mention the exact equipment or section affected and whether children use the area.",
    "Other Civic Issues": "Specify exact landmark, duration of the problem, and how many residents are affected.",
}

STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "near", "have", "has",
    "are", "was", "were", "been", "very", "here", "there", "please", "kindly",
    "about", "into", "over", "after", "before", "since", "days", "week", "our",
    "your", "not", "can", "will", "would", "could", "should", "they", "them",
}


def _enrich_telugu_text(text: str) -> tuple[str, str | None, list[str]]:
    extra_en = []
    hinted_cat = None
    matched_te = []
    for te_word, (en_equiv, cat) in TELUGU_KEYWORD_HINTS.items():
        if te_word in (text or ""):
            extra_en.append(en_equiv)
            matched_te.append(te_word)
            if hinted_cat is None:
                hinted_cat = cat
    enriched = f"{text} {' '.join(extra_en)}".strip()
    return enriched, hinted_cat, matched_te


def _extract_keywords(text: str, max_keywords: int = 6) -> list[str]:
    words = re.findall(r"[a-zA-Z]{4,}", (text or "").lower())
    seen = set()
    keywords = []
    for w in words:
        if w in STOP_WORDS or w in seen:
            continue
        seen.add(w)
        keywords.append(w)
        if len(keywords) >= max_keywords:
            break
    return keywords


def _build_suggested_title(category: str, text: str, keywords: list[str]) -> str:
    short_cat = category.split("&")[0].strip()
    if keywords:
        snippet = " ".join(keywords[:3]).title()
        return f"{short_cat} Issue: {snippet}"[:120]
    cleaned = " ".join((text or "").strip().split()[:7])
    return (cleaned[:117] + "...") if len(cleaned) > 120 else (cleaned or f"{short_cat} Complaint")


def compute_smart_priority(
    *,
    category: str,
    text: str,
    nearby_similar_count: int = 0,
    hours_elapsed: float = 0.0,
) -> dict:
    """Compute explainable priority score (Critical / High / Medium / Low)."""
    lowered = (text or "").lower()
    score = CATEGORY_RISK_WEIGHT.get(category, 12)
    reasons = [f"Base category risk for {category}: +{score}"]

    if any(kw in lowered for kw in CRITICAL_KEYWORDS):
        score += 45
        reasons.append("Critical life/safety hazard cue detected (+45)")
    elif any(kw in lowered for kw in URGENT_KEYWORDS):
        score += 30
        reasons.append("Urgent severity cue detected (+30)")
    elif any(kw in lowered for kw in HIGH_KEYWORDS):
        score += 18
        reasons.append("High-severity disruption cue detected (+18)")

    if any(kw in lowered for kw in SAFETY_KEYWORDS):
        score += 12
        reasons.append("Public safety risk mentioned (+12)")

    if any(kw in lowered for kw in AFFECTED_RESIDENTS_KEYWORDS):
        score += 10
        reasons.append("Broad community impact cue detected (+10)")

    if nearby_similar_count >= 1:
        bonus = min(15, nearby_similar_count * 5)
        score += bonus
        reasons.append(f"{nearby_similar_count} repeated nearby report(s) (+{bonus})")

    if hours_elapsed >= 48:
        score += 10
        reasons.append(f"Elapsed time >= 48h ({round(hours_elapsed, 1)}h) (+10)")

    if score >= 75:
        level = "critical"
    elif score >= 52:
        level = "high"
    elif score >= 30:
        level = "medium"
    else:
        level = "low"

    return {
        "priority": level,
        "priority_score": min(100, score),
        "method": "rule_based_multifactor_priority",
        "reasons": reasons,
    }


def assist_complaint_draft(
    *,
    description: str,
    title: str = "",
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict:
    """Analyze a citizen's draft description and return editable AI suggestions."""
    raw = f"{title} {description}".strip()
    enriched, te_category, te_keywords = _enrich_telugu_text(raw)

    verifier = get_verifier()
    nlp_res = verifier.nlp.predict(enriched)
    suggested_cat = te_category if te_category and nlp_res["confidence"] < 0.45 else nlp_res["predicted_category"]

    cat_row = Category.query.filter_by(name=suggested_cat).first()
    dept = cat_row.default_department if cat_row else None
    if not dept:
        dept_slug = CATEGORY_TO_DEPT_SLUG.get(suggested_cat)
        dept = Department.query.filter_by(slug=dept_slug).first() if dept_slug else None

    nearby_count = 0
    if latitude is not None and longitude is not None:
        setting = PlatformSetting.query.filter_by(key="duplicate_radius_meters").first()
        radius = float(setting.value) if setting else 150.0
        for c in Complaint.query.filter(Complaint.status != "rejected").limit(200).all():
            dist = haversine_meters(latitude, longitude, float(c.latitude), float(c.longitude))
            if dist <= radius and c.category == suggested_cat:
                nearby_count += 1

    keywords = te_keywords + _extract_keywords(enriched, max_keywords=max(1, 6 - len(te_keywords)))
    smart_priority = compute_smart_priority(
        category=suggested_cat,
        text=enriched,
        nearby_similar_count=nearby_count,
    )
    suggested_title = _build_suggested_title(suggested_cat, description, keywords)

    photo_tip = (
        cat_row.upload_guidelines
        if cat_row and cat_row.upload_guidelines
        else CATEGORY_UPLOAD_GUIDELINES.get(suggested_cat, CATEGORY_UPLOAD_GUIDELINES["Other Civic Issues"])
    )

    return {
        "method": f"hybrid_nlp ({nlp_res['backend']}) + rule_based_priority",
        "suggested_category": suggested_cat,
        "category_confidence": nlp_res["confidence"],
        "suggested_title": suggested_title,
        "keywords": keywords,
        "recommended_department_id": dept.id if dept else None,
        "recommended_department_name": dept.name if dept else "Municipal General Desk",
        "suggested_priority": smart_priority["priority"],
        "priority_details": smart_priority,
        "photo_guidance": photo_tip,
        "additional_info_suggestion": EXTRA_INFO_PROMPTS.get(
            suggested_cat, EXTRA_INFO_PROMPTS["Other Civic Issues"]
        ),
        "estimated_sla_hours": int(cat_row.sla_hours) if (cat_row and cat_row.sla_hours) else 48,
        "is_meaningful": bool(nlp_res["is_meaningful"] or te_keywords),
        "telugu_detected": bool(te_keywords),
    }


def find_similar_complaints_pre_submit(
    *,
    category: str,
    title: str,
    description: str,
    latitude: float,
    longitude: float,
    radius_meters: float | None = None,
    limit: int = 5,
) -> dict:
    """Return privacy-safe nearby similar complaints so citizen can support instead of duplicating."""
    if radius_meters is None:
        setting = PlatformSetting.query.filter_by(key="duplicate_radius_meters").first()
        radius_meters = float(setting.value) if setting else 150.0

    combined = f"{title} {description}".strip()
    enriched, _, _ = _enrich_telugu_text(combined)
    candidates = (
        Complaint.query.filter(Complaint.status.notin_(("rejected", "withdrawn")))
        .order_by(Complaint.created_at.desc())
        .limit(200)
        .all()
    )

    matches = []
    for c in candidates:
        dist = haversine_meters(latitude, longitude, float(c.latitude), float(c.longitude))
        if dist > radius_meters:
            continue
        same_cat = c.category.lower() == (category or "").strip().lower()
        text_sim = text_cosine_similarity(enriched, f"{c.title} {c.description}")
        if same_cat or text_sim >= 0.25:
            score = round(min(1.0, (0.45 if same_cat else 0.0) + text_sim * 0.45 + max(0.0, 1 - dist / max(radius_meters, 1)) * 0.25), 3)
            matches.append(
                {
                    "id": c.id,
                    "tracking_code": c.tracking_code,
                    "title": c.title,
                    "category": c.category,
                    "status": c.status,
                    "approximate_location": c.ward or c.address_label or "Nearby area",
                    "distance_meters": round(dist, 1),
                    "similarity_score": score,
                    "support_count": len(c.supports),
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                }
            )

    matches.sort(key=lambda m: (-m["similarity_score"], m["distance_meters"]))
    return {
        "radius_meters": radius_meters,
        "matches": matches[:limit],
        "has_similar": len(matches) > 0,
    }
