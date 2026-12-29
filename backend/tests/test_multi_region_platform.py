"""Comprehensive Andhra Pradesh-only multi-district, security, queue, AI, SLA & feedback tests."""

from app.extensions import db
from app.models import (
    AdminRegionPermission,
    Department,
    Municipality,
    RegionWard,
    User,
)
from app.services.queue_service import generate_atomic_tracking_code
from app.utils.ap_districts import ANDHRA_PRADESH_DISTRICTS


def _login(client, email, password, endpoint="/api/auth/login"):
    resp = client.post(endpoint, json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_json()
    return {"Authorization": f"Bearer {resp.get_json()['access_token']}"}


def _seed_tirupati_actors(app):
    with app.app_context():
        tpt = Municipality.query.filter_by(code="TPT").first()
        tpt_ward = RegionWard.query.filter_by(municipality_id=tpt.id).first()
        tpt_dept = Department(
            municipality_id=tpt.id,
            name="Roads & Potholes",
            slug="tpt-roads",
            description="Tirupati roads",
        )
        db.session.add(tpt_dept)
        db.session.flush()

        tpt_admin = User(
            full_name="Tirupati Admin",
            email="tpt.admin@test.local",
            role="admin",
            municipality_id=tpt.id,
            country="India",
            state="Andhra Pradesh",
            district="Tirupati",
            city="Tirupati",
            region_verified=True,
        )
        tpt_admin.set_password("TptAdmin@123")

        tpt_citizen = User(
            full_name="Tirupati Citizen",
            email="tpt.citizen@test.local",
            role="citizen",
            municipality_id=tpt.id,
            ward_id=tpt_ward.id,
            country="India",
            state="Andhra Pradesh",
            district="Tirupati",
            city="Tirupati",
            region_verified=True,
        )
        tpt_citizen.set_password("TptCitizen@123")

        tpt_officer = User(
            full_name="Tirupati Officer",
            email="tpt.officer@test.local",
            role="officer",
            municipality_id=tpt.id,
            department_id=tpt_dept.id,
            country="India",
            state="Andhra Pradesh",
            district="Tirupati",
            city="Tirupati",
            region_verified=True,
            is_available=True,
        )
        tpt_officer.set_password("TptOfficer@123")

        db.session.add_all([tpt_admin, tpt_citizen, tpt_officer])
        db.session.flush()
        db.session.add(
            AdminRegionPermission(
                admin_user_id=tpt_admin.id,
                municipality_id=tpt.id,
                ward_id=None,
                permission_level="full",
            )
        )
        db.session.commit()
        return tpt.id, tpt_ward.id, tpt_dept.id


def test_ap_only_26_unique_districts_hierarchy(client):
    resp = client.get("/api/regions/hierarchy")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["state"] == "Andhra Pradesh"
    assert len(data["districts"]) == 26
    assert len(set(data["districts"])) == 26
    assert "Chittoor" in data["districts"]
    assert "Tirupati" in data["districts"]
    assert "Visakhapatnam" in data["districts"]
    assert "Parvathipuram Manyam" in data["districts"]
    assert "YSR Kadapa" in data["districts"]
    assert "Manyam" not in data["districts"]  # No duplicate
    assert len(ANDHRA_PRADESH_DISTRICTS) == 26

    # Non-AP district rejected cleanly
    bad = client.get("/api/regions/hierarchy?district=Bengaluru%20Urban")
    assert bad.status_code == 400

    # District-scoped municipality list returns only municipalities in that district
    ch_res = client.get("/api/regions/hierarchy?district=Chittoor")
    assert ch_res.status_code == 200
    names = [m["name"] for m in ch_res.get_json()["municipalities"]]
    assert "Kuppam Municipality" in names
    assert "Tirupati Municipal Corporation" not in names


def test_citizen_registration_no_postal_code_and_ap_only(app, client):
    with app.app_context():
        kpm = Municipality.query.filter_by(code="KPM").first()
        w = RegionWard.query.filter_by(municipality_id=kpm.id).first()
        kpm_id, w_id = kpm.id, w.id

    # Attempt privilege escalation via role="admin" on public signup -> MUST block (403)
    bad = client.post(
        "/api/auth/register",
        json={
            "full_name": "Evil User",
            "email": "evil@test.local",
            "password": "Password@123",
            "role": "admin",
            "district": "Chittoor",
            "municipality_id": kpm_id,
        },
    )
    assert bad.status_code == 403

    # Mismatched district vs municipality -> MUST reject (400)
    mismatch = client.post(
        "/api/auth/register",
        json={
            "full_name": "Wrong District",
            "email": "wrongdist@test.local",
            "password": "Password@123",
            "district": "Visakhapatnam",
            "municipality_id": kpm_id,
        },
    )
    assert mismatch.status_code == 400

    # Valid AP registration WITHOUT postal code
    ok = client.post(
        "/api/auth/register",
        json={
            "full_name": "Verified AP Citizen",
            "email": "ap.cit@test.local",
            "password": "Password@123",
            "phone": "+919999900001",
            "district": "Chittoor",
            "municipality_id": kpm_id,
            "ward_id": w_id,
            "residential_address": "12 Main Street, Kuppam",
        },
    )
    assert ok.status_code == 201, ok.get_json()
    u = ok.get_json()["user"]
    assert u["role"] == "citizen"
    assert u["state"] == "Andhra Pradesh"
    assert u["district"] == "Chittoor"
    assert u["municipality_id"] == kpm_id
    assert u["region_verified"] is True


def test_citizen_blocked_outside_registered_ap_municipality(app, client, citizen_headers):
    tpt_id, _, _ = _seed_tirupati_actors(app)

    # 1. Inside Kuppam (Chittoor) -> ALLOWED
    ok_resp = client.post(
        "/api/complaints",
        json={
            "title": "Exposed electrical wire near bus stand",
            "category": "Electricity & Streetlights",
            "description": "An exposed wire is sparking dangerously on the footpath near Kuppam bus stand.",
            "latitude": 12.7495,
            "longitude": 78.3430,
            "address_label": "Bus Stand Road, Kuppam",
            "priority": "normal",
        },
        headers=citizen_headers,
    )
    assert ok_resp.status_code == 201, ok_resp.get_json()
    c = ok_resp.get_json()["complaint"]
    assert c["tracking_code"].startswith("CFA-")
    assert c["ai_recommended_priority"] == "urgent"
    assert c["citizen_priority"] == "normal"

    # 2. Chittoor citizen travels to Visakhapatnam -> MUST BLOCK (403)
    outside_gps = client.post(
        "/api/complaints",
        json={
            "title": "Pothole on Beach Road Visakhapatnam",
            "category": "Roads & Potholes",
            "description": "Large pothole on Beach Road causing traffic delays.",
            "latitude": 17.7185,
            "longitude": 83.3312,
            "address_label": "Beach Road, Visakhapatnam",
        },
        headers=citizen_headers,
    )
    assert outside_gps.status_code == 403
    assert outside_gps.get_json()["code"] == "OUTSIDE_REGISTERED_REGION"

    # 3. Spoof municipality_id to Tirupati -> MUST BLOCK (403)
    tampered = client.post(
        "/api/complaints",
        json={
            "title": "Spoofed Tirupati request",
            "category": "Roads & Potholes",
            "description": "Attempting to submit under Tirupati municipality ID.",
            "latitude": 12.7490,
            "longitude": 78.3420,
            "municipality_id": tpt_id,
        },
        headers=citizen_headers,
    )
    assert tampered.status_code == 403


def test_strict_district_admin_isolation_chittoor_vs_tirupati(app, client, citizen_headers, admin_headers):
    tpt_id, _, _ = _seed_tirupati_actors(app)
    with app.app_context():
        kpm = Municipality.query.filter_by(code="KPM").first()
        kpm_id = kpm.id

    tpt_admin_headers = _login(client, "tpt.admin@test.local", "TptAdmin@123", "/api/auth/admin-login")
    tpt_citizen_headers = _login(client, "tpt.citizen@test.local", "TptCitizen@123")
    tpt_officer_headers = _login(client, "tpt.officer@test.local", "TptOfficer@123", "/api/auth/officer-login")

    # Citizen cannot use admin login portal
    assert client.post("/api/auth/admin-login", json={"email": "citizen@test.local", "password": "Citizen@123"}).status_code == 403

    # Submit 1 complaint in Chittoor (Kuppam), 1 in Tirupati
    k_res = client.post(
        "/api/complaints",
        json={
            "title": "Kuppam water pipeline leak",
            "category": "Water Supply",
            "description": "Main drinking water pipe leaking near market street in Kuppam.",
            "latitude": 12.7488,
            "longitude": 78.3422,
        },
        headers=citizen_headers,
    )
    assert k_res.status_code == 201
    k_code = k_res.get_json()["complaint"]["tracking_code"]

    t_res = client.post(
        "/api/complaints",
        json={
            "title": "Tirupati open manhole hazard",
            "category": "Drainage & Sewage",
            "description": "Open manhole on footpath in Tirupati causing severe fall risk.",
            "latitude": 13.6288,
            "longitude": 79.4192,
        },
        headers=tpt_citizen_headers,
    )
    assert t_res.status_code == 201
    t_code = t_res.get_json()["complaint"]["tracking_code"]

    # Tirupati admin sees ONLY Tirupati complaint
    t_list = client.get("/api/complaints", headers=tpt_admin_headers)
    assert t_list.status_code == 200
    t_codes = [c["tracking_code"] for c in t_list.get_json()["complaints"]]
    assert t_code in t_codes
    assert k_code not in t_codes

    # Cross-district access blocked (403)
    assert client.get(f"/api/complaints?municipality_id={kpm_id}", headers=tpt_admin_headers).status_code == 403
    assert client.get("/api/admin/dashboard", headers={**tpt_admin_headers, "X-Active-Region-Id": str(kpm_id)}).status_code == 403
    assert client.get(f"/api/complaints/{k_code}", headers=tpt_admin_headers).status_code == 403
    assert client.get(f"/api/complaints/{k_code}", headers=tpt_officer_headers).status_code == 403
    assert client.get(f"/api/complaints/{t_code}", headers=admin_headers).status_code == 403

    # Super Admin accesses both & cannot create non-AP municipality
    sa_headers = _login(client, "superadmin@test.local", "SuperAdmin@123", "/api/auth/admin-login")
    assert client.get("/api/super-admin/overview", headers=sa_headers).status_code == 200
    assert client.get("/api/super-admin/overview", headers=admin_headers).status_code == 403

    non_ap_muni = client.post(
        "/api/super-admin/municipalities",
        json={
            "name": "Fake Outside City",
            "code": "FOC",
            "district": "Bengaluru Urban",
            "city": "Bengaluru",
            "center_lat": 12.9716,
            "center_lng": 77.5946,
        },
        headers=sa_headers,
    )
    assert non_ap_muni.status_code == 400


def test_relocation_no_postal_and_feedback_isolation(app, client, citizen_headers, admin_headers):
    tpt_id, tpt_ward_id, _ = _seed_tirupati_actors(app)
    tpt_admin_headers = _login(client, "tpt.admin@test.local", "TptAdmin@123", "/api/auth/admin-login")

    # Citizen cannot directly change municipality_id
    assert client.put("/api/auth/me", json={"municipality_id": tpt_id}, headers=citizen_headers).status_code == 403

    # Relocation request WITHOUT postal code
    reloc = client.post(
        "/api/regions/change-requests",
        json={
            "new_municipality_id": tpt_id,
            "new_ward_id": tpt_ward_id,
            "new_address": "42 Alipiri Road, Tirupati",
            "reason": "Permanently relocated for employment.",
        },
        headers=citizen_headers,
    )
    assert reloc.status_code == 201, reloc.get_json()
    req_id = reloc.get_json()["request"]["id"]

    # Tirupati admin approves relocation
    assert client.patch(
        f"/api/admin/region-change-requests/{req_id}",
        json={"decision": "approved", "review_note": "Address verified."},
        headers=tpt_admin_headers,
    ).status_code == 200

    # Citizen now belongs to Tirupati (Andhra Pradesh)
    me = client.get("/api/auth/me", headers=citizen_headers).get_json()["user"]
    assert me["municipality_id"] == tpt_id
    assert me["state"] == "Andhra Pradesh"

    # Feedback isolation
    fb_res = client.post(
        "/api/feedback",
        json={"category": "website_experience", "rating": 5, "comment": "Smooth relocation flow!"},
        headers=citizen_headers,
    )
    assert fb_res.status_code == 201
    fb_id = fb_res.get_json()["feedback"]["id"]
    assert client.patch(f"/api/admin/feedback/{fb_id}", json={"status": "reviewed"}, headers=admin_headers).status_code == 403
    assert client.patch(f"/api/admin/feedback/{fb_id}", json={"status": "resolved", "admin_response": "Thank you!"}, headers=tpt_admin_headers).status_code == 200


def test_atomic_tracking_codes_no_duplicates(app):
    codes = []
    with app.app_context():
        for _ in range(25):
            codes.append(generate_atomic_tracking_code())
        db.session.commit()
    assert len(codes) == len(set(codes)) == 25
    assert all(c.startswith("CFA-") for c in codes)


def test_invalid_jwt_rejected(client):
    resp = client.get("/api/admin/dashboard", headers={"Authorization": "Bearer not.a.valid.jwt"})
    assert resp.status_code in (401, 422)
