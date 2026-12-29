"""Comprehensive tests for the CivicFix AI upgrade features (Phases 3–11)."""

import io
from pathlib import Path

from tests.conftest import make_test_image_bytes


def _create_officer(client, admin_headers, email: str, dept_slug: str):
    depts = client.get("/api/departments").get_json()["departments"]
    dept = next(d for d in depts if d["slug"] == dept_slug)
    created = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": f"Officer {dept_slug}",
            "email": email,
            "department_id": dept["id"],
            "designation": "Inspector",
        },
    )
    assert created.status_code == 201, created.get_json()
    body = created.get_json()
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": body["temporary_password"], "expected_role": "officer"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.get_json()['access_token']}"}
    return body["staff"], dept, headers


def test_map_rbac_and_filters(client, citizen_headers, admin_headers):
    officer, sanitation, san_headers = _create_officer(
        client, admin_headers, "san.map@test.local", "sanitation"
    )
    _, roads, _ = _create_officer(client, admin_headers, "road.map@test.local", "roads-transport")

    c1 = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Garbage overflow in Ward 4",
            "category": "Garbage & Sanitation",
            "description": "Large rotting garbage heap blocking the public footpath near bus stand.",
            "latitude": 12.7488,
            "longitude": 78.3422,
            "ward": "Ward 4",
        },
    ).get_json()["complaint"]
    c2 = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Severe pothole on highway road",
            "category": "Roads & Potholes",
            "description": "Large asphalt pothole posing immediate accident hazard near junction.",
            "latitude": 12.7440,
            "longitude": 78.3390,
            "ward": "Ward 2",
        },
    ).get_json()["complaint"]

    client.patch(
        f"/api/admin/complaints/{c1['id']}/assign",
        headers=admin_headers,
        json={"department_id": sanitation["id"], "assigned_officer_id": officer["id"]},
    )
    client.patch(
        f"/api/admin/complaints/{c2['id']}/assign",
        headers=admin_headers,
        json={"department_id": roads["id"]},
    )

    # Unauthenticated -> 401; Citizen -> 403
    assert client.get("/api/complaints/map").status_code == 401
    assert client.get("/api/complaints/map", headers=citizen_headers).status_code == 403

    # Admin sees all 2
    admin_map = client.get("/api/complaints/map", headers=admin_headers)
    assert admin_map.status_code == 200
    assert admin_map.get_json()["metadata"]["count"] == 2

    # Dept-scoped officer sees ONLY Sanitation complaint
    officer_map = client.get("/api/complaints/map", headers=san_headers)
    assert officer_map.status_code == 200
    features = officer_map.get_json()["features"]
    assert len(features) == 1
    assert features[0]["properties"]["tracking_code"] == c1["tracking_code"]
    assert features[0]["properties"]["assigned_officer_name"] == officer["full_name"]


def test_protected_image_serving_enforces_rbac(
    client, citizen_headers, other_citizen_headers, admin_headers
):
    _, sanitation, san_headers = _create_officer(
        client, admin_headers, "san.img@test.local", "sanitation"
    )
    _, _, road_headers = _create_officer(
        client, admin_headers, "road.img@test.local", "roads-transport"
    )

    img = make_test_image_bytes(320, 240, seed=71)
    created = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Garbage dump with photo evidence",
            "category": "Garbage & Sanitation",
            "description": "Overflowing waste pile photographed near market road entrance.",
            "latitude": "12.7491",
            "longitude": "78.3425",
            "images": (img, "evidence1.jpg"),
        },
        content_type="multipart/form-data",
    ).get_json()["complaint"]
    img_url = created["image_url"]

    client.patch(
        f"/api/admin/complaints/{created['id']}/assign",
        headers=admin_headers,
        json={"department_id": sanitation["id"]},
    )

    assert client.get(img_url).status_code == 401
    assert client.get(img_url, headers=other_citizen_headers).status_code == 403
    assert client.get(img_url, headers=road_headers).status_code == 403
    assert client.get(img_url, headers=citizen_headers).status_code == 200
    assert client.get(img_url, headers=san_headers).status_code == 200
    assert client.get(img_url, headers=admin_headers).status_code == 200


def test_complaint_withdrawal_workflow_and_security(
    client, citizen_headers, other_citizen_headers, admin_headers
):
    c = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Temporary garbage pile cleared early",
            "category": "Garbage & Sanitation",
            "description": "Market waste reported near central bus stop area.",
            "latitude": 12.7488,
            "longitude": 78.3422,
        },
    ).get_json()["complaint"]

    # Another citizen cannot withdraw
    assert (
        client.post(
            f"/api/complaints/{c['id']}/withdraw",
            headers=other_citizen_headers,
            json={"reason": "Not my complaint at all."},
        ).status_code
        == 403
    )

    # Optional withdrawal reason: overly long reason (>1000) is still rejected
    assert (
        client.post(
            f"/api/complaints/{c['id']}/withdraw",
            headers=citizen_headers,
            json={"reason": "x" * 1001},
        ).status_code
        == 400
    )

    # Valid withdrawal by owner
    ok = client.post(
        f"/api/complaints/{c['id']}/withdraw",
        headers=citizen_headers,
        json={"reason": "Issue was already cleaned up by local residents."},
    )
    assert ok.status_code == 200, ok.get_json()
    withdrawn = ok.get_json()["complaint"]
    assert withdrawn["status"] == "withdrawn"
    assert withdrawn["withdrawal_reason"] == "Issue was already cleaned up by local residents."
    assert withdrawn["withdrawn_at"] is not None
    assert any(h["status"] == "withdrawn" for h in withdrawn["status_history"])

    # Duplicate withdrawal rejected with 409
    assert (
        client.post(
            f"/api/complaints/{c['id']}/withdraw",
            headers=citizen_headers,
            json={"reason": "Trying to withdraw a second time."},
        ).status_code
        == 409
    )

    # Citizen dashboard reflects withdrawn count
    dash = client.get("/api/dashboard/citizen", headers=citizen_headers).get_json()
    assert dash["stats"]["withdrawn"] == 1

    # Notifications recorded for citizen
    notifs = client.get("/api/notifications", headers=citizen_headers).get_json()
    assert len(notifs["notifications"]) >= 2
    assert any("withdrawn" in n["title"].lower() for n in notifs["notifications"])

    # Resolved complaint cannot be withdrawn
    c2 = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Water pipe leak near school",
            "category": "Water Supply",
            "description": "Drinking water leak near primary school gate.",
            "latitude": 12.7510,
            "longitude": 78.3440,
        },
    ).get_json()["complaint"]
    client.patch(
        f"/api/admin/complaints/{c2['id']}/status",
        headers=admin_headers,
        json={"status": "resolved", "resolution_notes": "Leak fixed."},
    )
    assert (
        client.post(
            f"/api/complaints/{c2['id']}/withdraw",
            headers=citizen_headers,
            json={"reason": "Too late to withdraw resolved issue."},
        ).status_code
        == 400
    )


def test_multi_image_upload_dedup_and_limit(client, citizen_headers):
    img1_bytes = make_test_image_bytes(320, 240, seed=11).getvalue()
    img2_bytes = make_test_image_bytes(320, 240, seed=22).getvalue()

    # Identical duplicate image in same submission is deduplicated (3 files -> 2 stored)
    resp = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Multiple potholes along main road",
            "category": "Roads & Potholes",
            "description": "Several broken road patches and potholes photographed along main street.",
            "latitude": "12.7470",
            "longitude": "78.3415",
            "images": [
                (io.BytesIO(img1_bytes), "pothole_a.jpg"),
                (io.BytesIO(img1_bytes), "pothole_a_dup.jpg"),
                (io.BytesIO(img2_bytes), "pothole_b.jpg"),
            ],
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201, resp.get_json()
    created = resp.get_json()["complaint"]
    assert len(created["images"]) == 2

    # More than 5 images rejected
    six_files = [
        (make_test_image_bytes(160, 120, seed=i), f"img_{i}.jpg") for i in range(6)
    ]
    too_many = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Too many photos test",
            "category": "Other Civic Issues",
            "description": "Testing server-side maximum image count enforcement.",
            "latitude": "12.7480",
            "longitude": "78.3420",
            "images": six_files,
        },
        content_type="multipart/form-data",
    )
    assert too_many.status_code == 400


def test_resolution_feedback_and_notifications(
    client, citizen_headers, other_citizen_headers, admin_headers
):
    c = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Broken streetlight on Palace Road",
            "category": "Electricity & Streetlights",
            "description": "Streetlight completely dark outside community hall at night.",
            "latitude": 12.7540,
            "longitude": 78.3398,
        },
    ).get_json()["complaint"]

    # Feedback rejected before resolved
    assert (
        client.post(
            f"/api/complaints/{c['id']}/feedback",
            headers=citizen_headers,
            json={"rating": 5, "is_resolved_confirmed": True, "comment": "Early"},
        ).status_code
        == 400
    )

    client.patch(
        f"/api/admin/complaints/{c['id']}/status",
        headers=admin_headers,
        json={"status": "resolved", "resolution_notes": "Bulb and ballast replaced."},
    )

    # Non-owner blocked
    assert (
        client.post(
            f"/api/complaints/{c['id']}/feedback",
            headers=other_citizen_headers,
            json={"rating": 1, "is_resolved_confirmed": False},
        ).status_code
        == 403
    )

    # Owner submits feedback
    fb_resp = client.post(
        f"/api/complaints/{c['id']}/feedback",
        headers=citizen_headers,
        json={
            "rating": 5,
            "is_resolved_confirmed": True,
            "comment": "Light is working brightly now.",
        },
    )
    assert fb_resp.status_code == 200, fb_resp.get_json()
    assert fb_resp.get_json()["complaint"]["feedback"]["rating"] == 5

    admin_dash = client.get("/api/admin/dashboard", headers=admin_headers).get_json()
    assert admin_dash["kpis"]["avg_citizen_rating"] == 5.0
    assert admin_dash["kpis"]["feedback_count"] == 1

    # Notification mark-read isolation
    notifs = client.get("/api/notifications", headers=citizen_headers).get_json()["notifications"]
    first_id = notifs[0]["id"]
    assert client.patch(f"/api/notifications/{first_id}/read", headers=other_citizen_headers).status_code == 404
    assert client.patch(f"/api/notifications/{first_id}/read", headers=citizen_headers).status_code == 200
    assert client.patch("/api/notifications/read-all", headers=citizen_headers).status_code == 200
    after = client.get("/api/notifications", headers=citizen_headers).get_json()
    assert after["unread_count"] == 0


def test_admin_platform_endpoints_and_smart_recommender(
    client, citizen_headers, admin_headers, app
):
    officer, sanitation, san_headers = _create_officer(
        client, admin_headers, "rec.san@test.local", "sanitation"
    )
    c = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Garbage overflow in Ward 7",
            "category": "Garbage & Sanitation",
            "description": "Uncollected waste overflowing near school corner.",
            "latitude": 12.7520,
            "longitude": 78.3440,
            "ward": "Ward 7",
        },
    ).get_json()["complaint"]

    # Smart recommender is deterministic rule-based & admin-only
    assert (
        client.get(
            f"/api/admin/complaints/{c['id']}/recommended-officers", headers=citizen_headers
        ).status_code
        == 403
    )
    rec_resp = client.get(
        f"/api/admin/complaints/{c['id']}/recommended-officers", headers=admin_headers
    )
    assert rec_resp.status_code == 200
    rec_data = rec_resp.get_json()
    assert rec_data["method"] == "rule_based_weighted_scoring"
    assert rec_data["recommendations"][0]["officer_id"] == officer["id"]

    # Hotspots accessible to admin & officer, blocked for citizen
    assert client.get("/api/admin/analytics/hotspots", headers=citizen_headers).status_code == 403
    assert client.get("/api/admin/analytics/hotspots", headers=san_headers).status_code == 200
    hotspots = client.get("/api/admin/analytics/hotspots", headers=admin_headers).get_json()
    assert hotspots["total_complaints_in_window"] == 1

    # Citizens list & status toggle (admin-only)
    assert client.get("/api/admin/citizens", headers=san_headers).status_code == 403
    cit_list = client.get("/api/admin/citizens", headers=admin_headers).get_json()
    assert cit_list["total"] == 2
    target_cit = cit_list["citizens"][0]
    assert (
        client.patch(
            f"/api/admin/citizens/{target_cit['id']}/status",
            headers=admin_headers,
            json={"is_active": False},
        ).status_code
        == 200
    )

    # Categories CRUD
    cat_create = client.post(
        "/api/admin/categories",
        headers=admin_headers,
        json={
            "name": "Public Sanitation",
            "description": "Unclean public spaces and toilets.",
            "upload_guidelines": "Capture wide shot of sanitation issue.",
            "default_department_id": sanitation["id"],
        },
    )
    assert cat_create.status_code == 201
    assert len(client.get("/api/categories").get_json()["categories"]) >= 1

    # Regional admin MUST NOT mutate platform-wide settings (super_admin only)
    assert (
        client.put(
            "/api/admin/settings",
            headers=admin_headers,
            json={"settings": {"max_images_per_complaint": "4", "storage_quota_mb": "250"}},
        ).status_code
        == 403
    )
    sa_resp = client.post(
        "/api/auth/admin-login",
        json={"email": "superadmin@test.local", "password": "SuperAdmin@123"},
    )
    assert sa_resp.status_code == 200
    sa_headers = {"Authorization": f"Bearer {sa_resp.get_json()['access_token']}"}
    upd = client.put(
        "/api/admin/settings",
        headers=sa_headers,
        json={"settings": {"max_images_per_complaint": "4", "storage_quota_mb": "250"}},
    )
    assert upd.status_code == 200
    assert (
        client.put(
            "/api/admin/settings",
            headers=sa_headers,
            json={"settings": {"max_images_per_complaint": "-1"}},
        ).status_code
        == 400
    )

    # Storage stats & safe orphan cleanup (cleanup restricted to super_admin)
    assert client.get("/api/admin/storage", headers=admin_headers).status_code == 200
    assert client.post("/api/admin/storage/cleanup", headers=admin_headers).status_code == 403
    orphan_path = Path(app.config["UPLOAD_FOLDER"]) / "orphan_test_file.jpg"
    orphan_path.write_bytes(b"orphaned-data")
    stats = client.get("/api/admin/storage", headers=admin_headers).get_json()
    assert stats["orphaned_files_count"] == 1
    cleaned = client.post("/api/admin/storage/cleanup", headers=sa_headers).get_json()
    assert cleaned["removed_count"] == 1
    assert not orphan_path.exists()

    # Duplicate review queue
    dups = client.get("/api/admin/duplicates", headers=admin_headers)
    assert dups.status_code == 200
    assert "duplicates" in dups.get_json()
