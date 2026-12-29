"""Unit tests for the CivicFix AI verification engine."""

from pathlib import Path

from app.ai.clip_classifier import CLIPClassifier
from app.ai.duplicate_detector import find_duplicate
from app.ai.image_analyzer import analyze_image
from app.ai.nlp_classifier import CivicNLPClassifier, suggest_priority
from app.ai.verifier import CivicFixVerifier
from tests.conftest import make_test_image_bytes


def test_nlp_classifies_garbage_complaint():
    clf = CivicNLPClassifier()
    result = clf.predict("Overflowing garbage bin rotting waste foul smell near roadside market")
    assert result["predicted_category"] == "Garbage & Sanitation"
    assert result["is_meaningful"] is True
    assert result["confidence"] > 0.25


def test_nlp_classifies_road_pothole_complaint():
    clf = CivicNLPClassifier()
    result = clf.predict("Deep pothole damaged asphalt main road causing bike accident")
    assert result["predicted_category"] == "Roads & Potholes"
    assert suggest_priority("Deep pothole causing accident") == "urgent"


def test_nlp_flags_gibberish_text():
    clf = CivicNLPClassifier()
    result = clf.predict("asdf")
    assert result["is_meaningful"] is False
    assert result["confidence"] <= 0.25


def test_image_analyzer_scores_clear_vs_dark_blank(tmp_path: Path):
    clear_path = tmp_path / "clear.jpg"
    clear_path.write_bytes(make_test_image_bytes(320, 240, seed=10, brightness=130).getvalue())
    clear_info = analyze_image(str(clear_path))
    assert clear_info["has_image"] is True
    assert clear_info["phash"] is not None
    assert clear_info["quality_score"] >= 0.75

    dark_path = tmp_path / "dark.jpg"
    dark_path.write_bytes(
        make_test_image_bytes(100, 100, seed=11, brightness=10, blurry=True).getvalue()
    )
    dark_info = analyze_image(str(dark_path))
    assert dark_info["quality_score"] < 0.5
    assert len(dark_info["issues"]) >= 2


def test_clip_classifier_reports_unavailable_when_disabled(tmp_path: Path):
    img_path = tmp_path / "sample.jpg"
    img_path.write_bytes(make_test_image_bytes().getvalue())
    clip = CLIPClassifier(enabled=False)
    res = clip.predict(str(img_path))
    assert res["available"] is False
    assert res["predicted_category"] is None
    assert "disabled" in res["reason"].lower()


def test_duplicate_detector_catches_matching_phash_and_nearby_gps():
    candidates = [
        {
            "id": 101,
            "tracking_code": "CF-2026-101",
            "category": "Garbage & Sanitation",
            "title": "Garbage dump on bus stand road",
            "description": "Overflowing trash pile near entrance",
            "image_phash": "abcdef0123456789",
            "latitude": 12.7488,
            "longitude": 78.3422,
        }
    ]
    dup = find_duplicate(
        phash="abcdef0123456788",  # Hamming distance 1
        latitude=12.7490,
        longitude=78.3423,
        text="Overflowing trash pile near bus stand entrance",
        category="Garbage & Sanitation",
        candidates=candidates,
    )
    assert dup["is_duplicate"] is True
    assert dup["duplicate_of_complaint_id"] == 101
    assert dup["duplicate_of_tracking_code"] == "CF-2026-101"


def test_duplicate_detector_ignores_distant_location():
    candidates = [
        {
            "id": 102,
            "tracking_code": "CF-2026-102",
            "category": "Garbage & Sanitation",
            "title": "Garbage pile near station",
            "description": "Trash heap blocking road",
            "image_phash": "0000000000000000",
            "latitude": 12.8000,
            "longitude": 78.4000,
        }
    ]
    dup = find_duplicate(
        phash="ffffffffffffffff",
        latitude=12.7488,
        longitude=78.3422,
        text="Streetlight not working near school lane",
        category="Electricity & Streetlights",
        candidates=candidates,
    )
    assert dup["is_duplicate"] is False


def test_verifier_detects_category_mismatch(tmp_path: Path):
    img_path = tmp_path / "issue.jpg"
    img_path.write_bytes(make_test_image_bytes(320, 240, seed=7).getvalue())
    verifier = CivicFixVerifier(enable_clip=False)
    res = verifier.verify(
        category="Water Supply",
        title="Deep pothole on highway road",
        description="Broken asphalt crater causing bike accidents and bumpy traffic on main road",
        latitude=12.7488,
        longitude=78.3422,
        image_path=str(img_path),
    )
    assert res["nlp_predicted_category"] == "Roads & Potholes"
    assert res["analysis_details"]["category_matches_nlp"] is False
