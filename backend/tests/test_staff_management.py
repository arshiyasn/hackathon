"""Tests for Staff Management System, RBAC, department scoping, and resolution photo uploads."""

import io

from app.extensions import db
from app.models import User
from tests.conftest import make_test_image_bytes


def test_admin_creates_staff_with_auto_temp_password_and_staff_can_login(
    client, admin_headers, app
):
    depts = client.get("/api/departments").get_json()["departments"]
    sanitation = next(d for d in depts if d["slug"] == "sanitation")

    create_resp = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Ramesh Kumar",
            "email": "ramesh@kuppam.civicfix.in",
            "phone": "+91-98480-22222",
            "department_id": sanitation["id"],
            "designation": "Sanitation Inspector",
        },
    )
    assert create_resp.status_code == 201, create_resp.get_json()
    body = create_resp.get_json()
    staff = body["staff"]
    temp_pw = body["temporary_password"]

    assert staff["role"] == "officer"
    assert staff["designation"] == "Sanitation Inspector"
    assert staff["department_id"] == sanitation["id"]
    assert staff["must_change_password"] is True
    assert "password_hash" not in staff
    assert "password" not in staff
    assert len(temp_pw) >= 12

    # Ensure plaintext password is NEVER stored in DB or exposed in GET
    with app.app_context():
        saved = db.session.get(User, staff["id"])
        assert saved.password_hash != temp_pw
        assert saved.check_password(temp_pw) is True

    list_resp = client.get("/api/admin/staff", headers=admin_headers)
    assert list_resp.status_code == 200
    assert list_resp.get_json()["total"] == 1
    assert "temporary_password" not in list_resp.get_json()["staff"][0]
    assert "password_hash" not in list_resp.get_json()["staff"][0]

    # Staff can log in as officer, NOT as admin
    bad_role = client.post(
        "/api/auth/login",
        json={
            "email": "ramesh@kuppam.civicfix.in",
            "password": temp_pw,
            "expected_role": "admin",
        },
    )
    assert bad_role.status_code == 403

    good_login = client.post(
        "/api/auth/login",
        json={
            "email": "ramesh@kuppam.civicfix.in",
            "password": temp_pw,
            "expected_role": "officer",
        },
    )
    assert good_login.status_code == 200
    assert good_login.get_json()["user"]["role"] == "officer"

    # Officer cannot access admin staff endpoints
    officer_headers = {"Authorization": f"Bearer {good_login.get_json()['access_token']}"}
    assert client.get("/api/admin/staff", headers=officer_headers).status_code == 403
    assert (
        client.post(
            "/api/admin/staff",
            headers=officer_headers,
            json={
                "full_name": "Rogue Staff",
                "email": "rogue@test.local",
                "department_id": sanitation["id"],
                "designation": "Inspector",
            },
        ).status_code
        == 403
    )


def test_staff_creation_rejects_duplicate_email_role_escalation_and_citizen(
    client, admin_headers, citizen_headers
):
    depts = client.get("/api/departments").get_json()["departments"]
    sanitation_id = depts[0]["id"]

    # Duplicate email
    dup = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Dup",
            "email": "citizen@test.local",
            "department_id": sanitation_id,
            "designation": "Inspector",
        },
    )
    assert dup.status_code == 409

    # Role escalation attempt (unknown field rejected)
    esc = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Escalate",
            "email": "esc@test.local",
            "department_id": sanitation_id,
            "designation": "Inspector",
            "role": "admin",
        },
    )
    assert esc.status_code == 400

    # Invalid department
    bad_dept = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "No Dept",
            "email": "nodept@test.local",
            "department_id": 99999,
            "designation": "Inspector",
        },
    )
    assert bad_dept.status_code == 404

    # Citizen blocked from creating staff
    blocked = client.post(
        "/api/admin/staff",
        headers=citizen_headers,
        json={
            "full_name": "Blocked",
            "email": "blocked@test.local",
            "department_id": sanitation_id,
            "designation": "Inspector",
        },
    )
    assert blocked.status_code == 403


def test_admin_edit_reassign_deactivate_reactivate_and_reset_password(client, admin_headers):
    depts = client.get("/api/departments").get_json()["departments"]
    sanitation = next(d for d in depts if d["slug"] == "sanitation")
    roads = next(d for d in depts if d["slug"] == "roads-transport")

    created = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Sita Devi",
            "email": "sita@kuppam.civicfix.in",
            "department_id": sanitation["id"],
            "designation": "Junior Officer",
        },
    ).get_json()
    sid = created["staff"]["id"]
    old_pw = created["temporary_password"]

    # Edit & reassign department
    upd = client.patch(
        f"/api/admin/staff/{sid}",
        headers=admin_headers,
        json={
            "designation": "Senior Road Engineer",
            "phone": "+91-90000-55555",
            "department_id": roads["id"],
        },
    )
    assert upd.status_code == 200
    assert upd.get_json()["staff"]["department_id"] == roads["id"]
    assert upd.get_json()["staff"]["designation"] == "Senior Road Engineer"

    # Cannot escalate via edit
    esc = client.patch(
        f"/api/admin/staff/{sid}",
        headers=admin_headers,
        json={"role": "admin"},
    )
    assert esc.status_code == 400

    # Department stats include staff_count
    dept_stats = client.get("/api/departments?include_stats=1").get_json()["departments"]
    roads_stat = next(d for d in dept_stats if d["id"] == roads["id"])
    assert roads_stat["staff_count"] == 1

    # Deactivate blocks login
    deact = client.patch(
        f"/api/admin/staff/{sid}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.get_json()["staff"]["is_active"] is False
    blocked_login = client.post(
        "/api/auth/login",
        json={"email": "sita@kuppam.civicfix.in", "password": old_pw},
    )
    assert blocked_login.status_code == 403

    # Reactivate restores login
    client.patch(
        f"/api/admin/staff/{sid}/status",
        headers=admin_headers,
        json={"is_active": True},
    )

    # Reset password invalidates old password
    reset = client.post(f"/api/admin/staff/{sid}/reset-password", headers=admin_headers)
    assert reset.status_code == 200
    new_pw = reset.get_json()["temporary_password"]
    assert new_pw != old_pw
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "sita@kuppam.civicfix.in", "password": old_pw},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "sita@kuppam.civicfix.in", "password": new_pw},
        ).status_code
        == 200
    )

    # Cannot modify non-officer accounts via staff endpoint
    with_admin = client.get("/api/auth/me", headers=admin_headers).get_json()["user"]
    assert (
        client.patch(
            f"/api/admin/staff/{with_admin['id']}",
            headers=admin_headers,
            json={"designation": "Hack"},
        ).status_code
        == 404
    )


def test_officer_department_scoping_inspection_notes_and_resolution_photo(
    client, admin_headers, citizen_headers
):
    depts = client.get("/api/departments").get_json()["departments"]
    sanitation = next(d for d in depts if d["slug"] == "sanitation")
    roads = next(d for d in depts if d["slug"] == "roads-transport")

    # Create Sanitation officer
    staff_resp = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Kiran Rao",
            "email": "kiran@kuppam.civicfix.in",
            "department_id": sanitation["id"],
            "designation": "Sanitation Supervisor",
        },
    ).get_json()
    kiran_login = client.post(
        "/api/auth/login",
        json={
            "email": "kiran@kuppam.civicfix.in",
            "password": staff_resp["temporary_password"],
            "expected_role": "officer",
        },
    ).get_json()
    kiran_headers = {"Authorization": f"Bearer {kiran_login['access_token']}"}

    # Create 2 complaints and assign one to Sanitation, one to Roads
    c_san = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Garbage overflow in ward 4",
            "category": "Garbage & Sanitation",
            "description": "Large trash pile rotting near bus stand entrance.",
            "latitude": 12.7488,
            "longitude": 78.3422,
        },
    ).get_json()["complaint"]
    c_road = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Deep pothole near junction",
            "category": "Roads & Potholes",
            "description": "Broken asphalt road causing bike accidents.",
            "latitude": 12.7435,
            "longitude": 78.3381,
        },
    ).get_json()["complaint"]

    client.patch(
        f"/api/admin/complaints/{c_san['id']}/assign",
        headers=admin_headers,
        json={"department_id": sanitation["id"]},
    )
    client.patch(
        f"/api/admin/complaints/{c_road['id']}/assign",
        headers=admin_headers,
        json={"department_id": roads["id"]},
    )

    # List returns ONLY Sanitation complaint
    officer_list = client.get("/api/complaints", headers=kiran_headers).get_json()["complaints"]
    assert [c["id"] for c in officer_list] == [c_san["id"]]

    # Accessing or updating Roads complaint returns 403
    assert client.get(f"/api/complaints/{c_road['id']}", headers=kiran_headers).status_code == 403
    assert (
        client.patch(
            f"/api/admin/complaints/{c_road['id']}/status",
            headers=kiran_headers,
            json={"status": "in_progress"},
        ).status_code
        == 403
    )
    assert (
        client.post(f"/api/complaints/{c_road['id']}/reverify", headers=kiran_headers).status_code
        == 403
    )

    # Reject corrupted resolution photo
    bad_photo = client.patch(
        f"/api/admin/complaints/{c_san['id']}/status",
        headers=kiran_headers,
        data={"status": "resolved", "resolution_image": (io.BytesIO(b"bad"), "bad.jpg")},
        content_type="multipart/form-data",
    )
    assert bad_photo.status_code == 400

    # Valid resolution photo + inspection notes + status history recorded
    img = make_test_image_bytes(320, 240, seed=55)
    resolved_resp = client.patch(
        f"/api/admin/complaints/{c_san['id']}/status",
        headers=kiran_headers,
        data={
            "status": "resolved",
            "note": "Cleared garbage heap and disinfected area.",
            "inspection_notes": "Site inspected at 10 AM; 2 truckloads removed.",
            "resolution_notes": "Area cleaned and sanitized.",
            "resolution_image": (img, "resolved.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert resolved_resp.status_code == 200, resolved_resp.get_json()
    resolved = resolved_resp.get_json()["complaint"]
    assert resolved["status"] == "resolved"
    assert resolved["inspection_notes"] == "Site inspected at 10 AM; 2 truckloads removed."
    assert resolved["resolution_image_url"].startswith("/uploads/complaints/")
    assert any(
        "Resolution photograph uploaded" in (h["note"] or "")
        for h in resolved["status_history"]
    )


def test_assign_complaint_to_department_and_specific_staff_member(
    client, admin_headers, citizen_headers
):
    depts = client.get("/api/departments").get_json()["departments"]
    sanitation = next(d for d in depts if d["slug"] == "sanitation")
    roads = next(d for d in depts if d["slug"] == "roads-transport")

    san_officer = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Anita Sanitation",
            "email": "anita@kuppam.civicfix.in",
            "department_id": sanitation["id"],
            "designation": "Inspector",
        },
    ).get_json()["staff"]

    road_officer = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Vijay Roads",
            "email": "vijay@kuppam.civicfix.in",
            "department_id": roads["id"],
            "designation": "Engineer",
        },
    ).get_json()["staff"]

    complaint = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Waste dump near market road",
            "category": "Garbage & Sanitation",
            "description": "Large rotting garbage heap piled near market entrance.",
            "latitude": 12.7488,
            "longitude": 78.3422,
        },
    ).get_json()["complaint"]

    # Reject assigning a Roads officer to a Sanitation department complaint
    mismatch = client.patch(
        f"/api/admin/complaints/{complaint['id']}/assign",
        headers=admin_headers,
        json={
            "department_id": sanitation["id"],
            "assigned_officer_id": road_officer["id"],
        },
    )
    assert mismatch.status_code == 400

    # Valid assignment to Sanitation department + Anita
    ok = client.patch(
        f"/api/admin/complaints/{complaint['id']}/assign",
        headers=admin_headers,
        json={
            "department_id": sanitation["id"],
            "assigned_officer_id": san_officer["id"],
            "priority": "urgent",
        },
    )
    assert ok.status_code == 200, ok.get_json()
    assigned = ok.get_json()["complaint"]
    assert assigned["department_id"] == sanitation["id"]
    assert assigned["assigned_officer_id"] == san_officer["id"]
    assert assigned["assigned_officer_name"] == "Anita Sanitation"
    assert any("Anita Sanitation" in (h["note"] or "") for h in assigned["status_history"])

    # Reject assigning an inactive officer
    client.patch(
        f"/api/admin/staff/{san_officer['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    inactive_resp = client.patch(
        f"/api/admin/complaints/{complaint['id']}/assign",
        headers=admin_headers,
        json={
            "department_id": sanitation["id"],
            "assigned_officer_id": san_officer["id"],
        },
    )
    assert inactive_resp.status_code == 400
