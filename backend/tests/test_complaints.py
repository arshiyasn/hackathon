"""Integration tests for complaint submission, tracking, duplicates, and admin workflow."""

import io

from tests.conftest import make_test_image_bytes


def test_submit_complaint_with_photo_and_ai_verification(client, citizen_headers):
    img = make_test_image_bytes(360, 260, seed=99)
    resp = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Overflowing garbage bin at bus stand",
            "category": "Garbage & Sanitation",
            "description": "Large trash heap rotting plastic waste foul smell overflowing onto roadside footpath near Kuppam bus stand.",
            "latitude": "12.7488",
            "longitude": "78.3422",
            "address_label": "Kuppam Bus Stand",
            "image": (img, "garbage.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201, resp.get_json()
    complaint = resp.get_json()["complaint"]
    assert complaint["tracking_code"].startswith("CFA-")
    assert complaint["image_url"].startswith("/uploads/complaints/")
    assert complaint["ai_verification"] is not None
    assert complaint["ai_verification"]["is_duplicate"] is False
    assert len(complaint["verification_history"]) == 1
    assert len(complaint["status_history"]) >= 2


def test_submit_rejects_corrupted_image_upload(client, citizen_headers):
    fake_file = io.BytesIO(b"not-a-real-jpeg-binary")
    resp = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Broken pipe near market",
            "category": "Water Supply",
            "description": "Drinking water pipeline leaking heavily near market street corner.",
            "latitude": "12.7490",
            "longitude": "78.3420",
            "image": (fake_file, "fake.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    assert "not a valid image" in resp.get_json()["error"].lower()


def test_duplicate_complaint_flagged_on_submission(client, citizen_headers):
    img_bytes = make_test_image_bytes(320, 240, seed=123).getvalue()
    first = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Garbage pile near main junction",
            "category": "Garbage & Sanitation",
            "description": "Overflowing garbage waste rotting trash on roadside near junction.",
            "latitude": "12.7488",
            "longitude": "78.3422",
            "image": (io.BytesIO(img_bytes), "dup1.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert first.status_code == 201
    first_code = first.get_json()["complaint"]["tracking_code"]

    second = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Garbage pile near main junction",
            "category": "Garbage & Sanitation",
            "description": "Overflowing garbage waste rotting trash on roadside near junction.",
            "latitude": "12.7489",
            "longitude": "78.3423",
            "image": (io.BytesIO(img_bytes), "dup2.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert second.status_code == 201
    ver = second.get_json()["complaint"]["ai_verification"]
    assert ver["is_duplicate"] is True
    assert ver["duplicate_of_tracking_code"] == first_code
    assert second.get_json()["complaint"]["status"] == "pending_review"


def test_citizen_cannot_view_other_citizens_complaint(
    client, citizen_headers, other_citizen_headers
):
    resp = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Streetlight out near temple lane",
            "category": "Electricity & Streetlights",
            "description": "Dark lane entire street light not working after sunset near temple.",
            "latitude": 12.7501,
            "longitude": 78.3435,
        },
    )
    tracking_code = resp.get_json()["complaint"]["tracking_code"]

    forbidden = client.get(f"/api/complaints/{tracking_code}", headers=other_citizen_headers)
    assert forbidden.status_code == 403

    owner = client.get(f"/api/complaints/{tracking_code}", headers=citizen_headers)
    assert owner.status_code == 200


def test_admin_assign_reverify_and_resolve_lifecycle(client, citizen_headers, admin_headers):
    create_resp = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Deep pothole near bus stop",
            "category": "Roads & Potholes",
            "description": "Severe pothole on asphalt main road causing bike accidents near bus stand.",
            "latitude": 12.7465,
            "longitude": 78.3401,
        },
    )
    cid = create_resp.get_json()["complaint"]["id"]

    # Re-verify appends a new history entry without overwriting the first
    reverify_resp = client.post(f"/api/complaints/{cid}/reverify", headers=admin_headers)
    assert reverify_resp.status_code == 200
    assert len(reverify_resp.get_json()["complaint"]["verification_history"]) == 2

    hist_resp = client.get(f"/api/complaints/{cid}/verifications", headers=admin_headers)
    assert hist_resp.status_code == 200
    assert len(hist_resp.get_json()["verifications"]) == 2

    # Assign department
    depts = client.get("/api/departments").get_json()["departments"]
    roads = next(d for d in depts if d["slug"] == "roads-transport")
    assign_resp = client.patch(
        f"/api/admin/complaints/{cid}/assign",
        headers=admin_headers,
        json={"department_id": roads["id"], "priority": "urgent"},
    )
    assert assign_resp.status_code == 200
    assigned = assign_resp.get_json()["complaint"]
    assert assigned["department_id"] == roads["id"]
    assert assigned["priority"] == "urgent"
    assert assigned["status"] == "assigned"

    # Resolve complaint
    resolve_resp = client.patch(
        f"/api/admin/complaints/{cid}/status",
        headers=admin_headers,
        json={
            "status": "resolved",
            "note": "Pothole patched and leveled.",
            "resolution_notes": "Cold-mix asphalt laid by field crew.",
        },
    )
    assert resolve_resp.status_code == 200
    resolved = resolve_resp.get_json()["complaint"]
    assert resolved["status"] == "resolved"
    assert resolved["resolved_at"] is not None
    assert resolved["resolution_notes"] == "Cold-mix asphalt laid by field crew."
