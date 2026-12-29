"""Tests for CivicFix AI municipal platform enhancements (AI assistant, SLA, escalation, reopen, support, audit, reset)."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import Complaint, PasswordResetToken, User


def test_ai_complaint_assistant_english_and_telugu(client, citizen_headers):
    en_resp = client.post(
        "/api/ai/assist",
        headers=citizen_headers,
        json={
            "description": "Open manhole on main road near school sparking danger for children and pedestrians.",
            "latitude": 12.7488,
            "longitude": 78.3422,
        },
    )
    assert en_resp.status_code == 200, en_resp.get_json()
    data = en_resp.get_json()
    assert data["suggested_category"] in ("Drainage & Sewage", "Electricity & Streetlights", "Roads & Potholes")
    assert data["suggested_priority"] in ("critical", "urgent", "high")
    assert data["suggested_title"]
    assert data["keywords"]
    assert data["photo_guidance"]
    assert data["additional_info_suggestion"]
    assert data["estimated_sla_hours"] > 0

    te_resp = client.post(
        "/api/ai/assist",
        headers=citizen_headers,
        json={
            "description": "మా వీధిలో చెత్త మరియు దుర్వాసన ఎక్కువగా ఉంది",
        },
    )
    assert te_resp.status_code == 200
    te_data = te_resp.get_json()
    assert te_data["telugu_detected"] is True
    assert te_data["suggested_category"] == "Garbage & Sanitation"


def test_pre_submit_duplicate_check_and_support_existing(
    client, citizen_headers, other_citizen_headers
):
    first = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Garbage overflow near Kuppam market",
            "category": "Garbage & Sanitation",
            "description": "Huge pile of garbage rotting near the market gate entrance.",
            "latitude": 12.7488,
            "longitude": 78.3422,
            "ward": "Ward 4",
        },
    ).get_json()["complaint"]

    chk = client.post(
        "/api/ai/check-duplicates",
        headers=other_citizen_headers,
        json={
            "category": "Garbage & Sanitation",
            "title": "Waste dump near market",
            "description": "Rotting garbage overflowing near market entrance.",
            "latitude": 12.7490,
            "longitude": 78.3424,
        },
    )
    assert chk.status_code == 200
    body = chk.get_json()
    assert body["has_similar"] is True
    assert body["matches"][0]["tracking_code"] == first["tracking_code"]

    # Support existing complaint
    sup1 = client.post(f"/api/complaints/{first['id']}/support", headers=other_citizen_headers)
    assert sup1.status_code == 200
    assert sup1.get_json()["support_count"] == 1
    assert sup1.get_json()["already_supported"] is False

    # Second support is idempotent
    sup2 = client.post(f"/api/complaints/{first['id']}/support", headers=other_citizen_headers)
    assert sup2.status_code == 200
    assert sup2.get_json()["already_supported"] is True
    assert sup2.get_json()["support_count"] == 1


def test_sla_deadline_overdue_escalation_and_audit_logs(
    client, citizen_headers, admin_headers, app
):
    cat_resp = client.post(
        "/api/admin/categories",
        headers=admin_headers,
        json={
            "name": "Street Hazards",
            "sla_hours": 12,
            "description": "Immediate road or street hazards.",
        },
    )
    assert cat_resp.status_code == 201
    assert cat_resp.get_json()["category"]["sla_hours"] == 12

    c = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Broken culvert slab hazard",
            "category": "Street Hazards",
            "description": "Large broken culvert slab posing severe public safety risk.",
            "latitude": 12.7495,
            "longitude": 78.3412,
        },
    ).get_json()["complaint"]
    assert c["sla_deadline_at"] is not None

    # Force deadline into past to test automatic overdue detection & escalation
    with app.app_context():
        row = db.session.get(Complaint, c["id"])
        row.sla_deadline_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=5)
        db.session.commit()

    scan = client.post("/api/admin/sla/check-escalations", headers=admin_headers)
    assert scan.status_code == 200
    assert scan.get_json()["newly_escalated_count"] == 1
    assert c["tracking_code"] in scan.get_json()["newly_escalated_codes"]

    esc_list = client.get("/api/admin/escalations", headers=admin_headers).get_json()
    assert esc_list["overdue_count"] >= 1
    assert len(esc_list["escalations"]) == 1

    # Citizen blocked from admin SLA scan & audit logs
    assert client.post("/api/admin/sla/check-escalations", headers=citizen_headers).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=citizen_headers).status_code == 403

    logs = client.get("/api/admin/audit-logs", headers=admin_headers).get_json()["logs"]
    assert any(l["action"] == "sla_escalate" for l in logs)


def test_priority_override_and_reopen_and_optional_withdraw_reason(
    client, citizen_headers, other_citizen_headers, admin_headers
):
    c = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Flickering lamp outside school",
            "category": "Electricity & Streetlights",
            "description": "Street lamp keeps flickering outside primary school gate.",
            "latitude": 12.7520,
            "longitude": 78.3400,
        },
    ).get_json()["complaint"]

    # Non-admin blocked from overriding priority
    assert (
        client.patch(
            f"/api/admin/complaints/{c['id']}/priority",
            headers=citizen_headers,
            json={"priority": "critical", "reason": "Trying to escalate myself"},
        ).status_code
        == 403
    )

    # Admin overrides priority with recorded reason
    ov = client.patch(
        f"/api/admin/complaints/{c['id']}/priority",
        headers=admin_headers,
        json={"priority": "critical", "reason": "Heavy school traffic after sunset."},
    )
    assert ov.status_code == 200
    assert ov.get_json()["complaint"]["priority"] == "critical"
    assert ov.get_json()["complaint"]["priority_override_reason"] == "Heavy school traffic after sunset."

    # Mark resolved -> requires citizen confirmation
    res = client.patch(
        f"/api/admin/complaints/{c['id']}/status",
        headers=admin_headers,
        json={"status": "resolved", "resolution_notes": "Replaced lamp bulb."},
    ).get_json()["complaint"]
    assert res["requires_citizen_confirmation"] is True

    # Other citizen cannot reopen
    assert (
        client.post(
            f"/api/complaints/{c['id']}/reopen",
            headers=other_citizen_headers,
            json={"reason": "Not my complaint."},
        ).status_code
        == 403
    )

    # Owning citizen reopens resolved complaint
    reopened = client.post(
        f"/api/complaints/{c['id']}/reopen",
        headers=citizen_headers,
        json={"reason": "Lamp went dark again after one hour."},
    )
    assert reopened.status_code == 200
    r_data = reopened.get_json()["complaint"]
    assert r_data["status"] == "in_progress"
    assert r_data["reopened_count"] == 1
    assert r_data["resolved_at"] is None

    # Optional withdrawal reason now succeeds cleanly
    wd = client.post(
        f"/api/complaints/{c['id']}/withdraw",
        headers=citizen_headers,
        json={"reason": ""},
    )
    assert wd.status_code == 200
    assert wd.get_json()["complaint"]["status"] == "withdrawn"

    # Officer performance & summary report endpoints (admin-only)
    assert client.get("/api/admin/officers/performance", headers=citizen_headers).status_code == 403
    assert client.get("/api/admin/officers/performance", headers=admin_headers).status_code == 200
    report = client.get("/api/admin/reports/summary", headers=admin_headers)
    assert report.status_code == 200
    assert report.get_json()["municipality"] == "Kuppam Municipality"


def test_forgot_and_reset_password_flow(client, app):
    # Unknown email returns generic non-enumerating 200
    r1 = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r1.status_code == 200
    assert r1.get_json()["email_delivery_configured"] is False

    # Existing user creates hashed token in DB
    r2 = client.post("/api/auth/forgot-password", json={"email": "citizen@test.local"})
    assert r2.status_code == 200
    with app.app_context():
        assert PasswordResetToken.query.count() == 1
        user = User.query.filter_by(email="citizen@test.local").first()
        raw_token = secrets.token_urlsafe(32)
        db.session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
                expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=15),
            )
        )
        db.session.commit()

    # Reset succeeds once
    ok = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword@456"},
    )
    assert ok.status_code == 200

    # Reusing token fails
    reused = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword@789"},
    )
    assert reused.status_code == 400

    # Login with new password works
    login_ok = client.post(
        "/api/auth/login",
        json={"email": "citizen@test.local", "password": "NewPassword@456", "expected_role": "citizen"},
    )
    assert login_ok.status_code == 200
