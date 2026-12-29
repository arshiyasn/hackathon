"""Comprehensive test suite covering all 12 SLA deadline, alert, escalation & security scenarios."""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import (
    AdminRegionPermission,
    Complaint,
    ComplaintAssignment,
    ComplaintEscalation,
    Department,
    Municipality,
    Notification,
    User,
)
from app.services.sla_service import (
    compute_sla_deadline,
    get_sla_monitoring_summary,
    run_sla_monitoring_cycle,
)


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _login(client, email, password):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _ensure_ap_regions_and_users(app):
    """Create isolated Tirupati & Chittoor fixtures + super_admin + officers + citizens."""
    with app.app_context():
        sa = User.query.filter_by(email="sa.sla@civicfix.ai").first()
        if not sa:
            sa = User(
                full_name="AP Super Admin",
                email="sa.sla@civicfix.ai",
                role="super_admin",
                country="India",
                state="Andhra Pradesh",
                region_verified=True,
                is_active=True,
            )
            sa.set_password("SuperPass@12345")
            db.session.add(sa)

        tpt = Municipality.query.filter_by(code="TPTSLA").first()
        if not tpt:
            tpt = Municipality(
                name="Tirupati Municipal Corp",
                slug="tirupati-sla-test",
                code="TPTSLA",
                municipality_type="municipal_corporation",
                country="India",
                state="Andhra Pradesh",
                district="Tirupati",
                city="Tirupati",
                center_lat=13.6288,
                center_lng=79.4192,
                radius_km=20.0,
                is_active=True,
            )
            db.session.add(tpt)
            db.session.flush()

        ctr = Municipality.query.filter_by(code="CTRSLA").first()
        if not ctr:
            ctr = Municipality(
                name="Chittoor Municipal Corp",
                slug="chittoor-sla-test",
                code="CTRSLA",
                municipality_type="municipal_corporation",
                country="India",
                state="Andhra Pradesh",
                district="Chittoor",
                city="Chittoor",
                center_lat=13.2172,
                center_lng=79.1003,
                radius_km=20.0,
                is_active=True,
            )
            db.session.add(ctr)
            db.session.flush()

        tpt_dept = Department.query.filter_by(slug="tptsla-roads").first()
        if not tpt_dept:
            tpt_dept = Department(
                municipality_id=tpt.id,
                name="Roads and Potholes",
                slug="tptsla-roads",
                is_active=True,
            )
            db.session.add(tpt_dept)
            db.session.flush()

        tpt_admin = User.query.filter_by(email="admin.tpt.sla@civicfix.ai").first()
        if not tpt_admin:
            tpt_admin = User(
                full_name="Tirupati SLA Admin",
                email="admin.tpt.sla@civicfix.ai",
                role="admin",
                municipality_id=tpt.id,
                country="India",
                state="Andhra Pradesh",
                district="Tirupati",
                city="Tirupati",
                region_verified=True,
                is_active=True,
            )
            tpt_admin.set_password("AdminPass@12345")
            db.session.add(tpt_admin)
            db.session.flush()
            db.session.add(
                AdminRegionPermission(
                    admin_user_id=tpt_admin.id,
                    municipality_id=tpt.id,
                    permission_level="full",
                )
            )

        ctr_admin = User.query.filter_by(email="admin.ctr.sla@civicfix.ai").first()
        if not ctr_admin:
            ctr_admin = User(
                full_name="Chittoor SLA Admin",
                email="admin.ctr.sla@civicfix.ai",
                role="admin",
                municipality_id=ctr.id,
                country="India",
                state="Andhra Pradesh",
                district="Chittoor",
                city="Chittoor",
                region_verified=True,
                is_active=True,
            )
            ctr_admin.set_password("AdminPass@12345")
            db.session.add(ctr_admin)
            db.session.flush()
            db.session.add(
                AdminRegionPermission(
                    admin_user_id=ctr_admin.id,
                    municipality_id=ctr.id,
                    permission_level="full",
                )
            )

        off1 = User.query.filter_by(email="officer1.tpt@civicfix.ai").first()
        if not off1:
            off1 = User(
                full_name="Officer Ravi",
                email="officer1.tpt@civicfix.ai",
                role="officer",
                municipality_id=tpt.id,
                department_id=tpt_dept.id,
                country="India",
                state="Andhra Pradesh",
                district="Tirupati",
                city="Tirupati",
                region_verified=True,
                is_available=True,
                is_active=True,
            )
            off1.set_password("OfficerPass@123")
            db.session.add(off1)

        off2 = User.query.filter_by(email="officer2.tpt@civicfix.ai").first()
        if not off2:
            off2 = User(
                full_name="Officer Lakshmi",
                email="officer2.tpt@civicfix.ai",
                role="officer",
                municipality_id=tpt.id,
                department_id=tpt_dept.id,
                country="India",
                state="Andhra Pradesh",
                district="Tirupati",
                city="Tirupati",
                region_verified=True,
                is_available=True,
                is_active=True,
            )
            off2.set_password("OfficerPass@123")
            db.session.add(off2)

        cit = User.query.filter_by(email="citizen.tpt.sla@civicfix.ai").first()
        if not cit:
            cit = User(
                full_name="Citizen Sai",
                email="citizen.tpt.sla@civicfix.ai",
                role="citizen",
                municipality_id=tpt.id,
                country="India",
                state="Andhra Pradesh",
                district="Tirupati",
                city="Tirupati",
                region_verified=True,
                is_active=True,
            )
            cit.set_password("CitizenPass@123")
            db.session.add(cit)

        db.session.commit()
        return {
            "sa_id": sa.id,
            "tpt_id": tpt.id,
            "ctr_id": ctr.id,
            "tpt_dept_id": tpt_dept.id,
            "tpt_admin_id": tpt_admin.id,
            "ctr_admin_id": ctr_admin.id,
            "off1_id": off1.id,
            "off2_id": off2.id,
            "cit_id": cit.id,
        }


def test_deadline_calculation_rules(app):
    """Scenario 1: 2-day target (48h), 3-day max (72h), faster deadlines for high/urgent priority."""
    base = datetime(2026, 12, 1, 10, 0, 0)
    with app.app_context():
        d_urgent = compute_sla_deadline("Roads & Potholes", base, priority="urgent")
        d_high = compute_sla_deadline("Roads & Potholes", base, priority="high")
        d_normal = compute_sla_deadline("Roads & Potholes", base, priority="normal")
        d_low = compute_sla_deadline("Roads & Potholes", base, priority="low")

        assert (d_urgent - base) == timedelta(hours=24)
        assert (d_high - base) == timedelta(hours=36)
        assert (d_normal - base) == timedelta(hours=48)
        assert (d_low - base) == timedelta(hours=72)


def test_full_5_stage_sla_lifecycle_and_deduplication(app, client):
    """Scenarios 2, 4, 5, 6, 7, 10: Auto-assign, notifications, 12h/24h/48h/72h stages & no duplicates."""
    ids = _ensure_ap_regions_and_users(app)
    cit_headers = _login(client, "citizen.tpt.sla@civicfix.ai", "CitizenPass@123")

    # Submit a complaint in Tirupati (auto-routes to Roads dept + available officer)
    resp = client.post(
        "/api/complaints",
        headers=cit_headers,
        json={
            "title": "Deep pothole near Tirupati bus stand",
            "category": "Roads & Potholes",
            "description": "Large dangerous pothole blocking main bus lane causing traffic risk.",
            "latitude": 13.6288,
            "longitude": 79.4192,
            "address_label": "APSRTC Main Road, Tirupati",
            "priority": "normal",
        },
    )
    assert resp.status_code == 201, resp.get_data(as_text=True)
    comp = resp.get_json()["complaint"]
    cid = comp["id"]
    code = comp["tracking_code"]

    assert comp["sla_deadline_at"] is not None
    assert comp["assigned_officer_id"] in (ids["off1_id"], ids["off2_id"])
    assigned_officer_id = comp["assigned_officer_id"]

    with app.app_context():
        c = db.session.get(Complaint, cid)
        submit_time = c.created_at
        # Stage 1: Officer & Citizen notifications exist immediately
        assert Notification.query.filter_by(user_id=assigned_officer_id, complaint_id=cid, event_type="assigned").count() == 1
        assert Notification.query.filter_by(user_id=ids["cit_id"], complaint_id=cid, event_type="submitted").count() == 1

        # Stage 2 (13h unacknowledged): Reminder to officer & admin
        s2 = run_sla_monitoring_cycle(now=submit_time + timedelta(hours=13))
        assert code in s2["stage2_ack_reminders"]
        assert Notification.query.filter_by(user_id=assigned_officer_id, complaint_id=cid, event_type="ack_reminder").count() == 1
        assert Notification.query.filter_by(user_id=ids["tpt_admin_id"], complaint_id=cid, event_type="ack_reminder_admin").count() == 1

        # Dedup check: running Stage 2 again does NOT duplicate alerts
        s2_dup = run_sla_monitoring_cycle(now=submit_time + timedelta(hours=14))
        assert code not in s2_dup["stage2_ack_reminders"]
        assert Notification.query.filter_by(user_id=assigned_officer_id, complaint_id=cid, event_type="ack_reminder").count() == 1

        # Stage 3 (25h unacknowledged): Escalates to Super Administrator
        s3 = run_sla_monitoring_cycle(now=submit_time + timedelta(hours=25))
        assert code in s3["stage3_ack_escalations"]
        assert Notification.query.filter_by(user_id=ids["sa_id"], complaint_id=cid, event_type="unacknowledged_escalation").count() == 1
        db.session.refresh(c)
        assert c.is_escalated is True
        assert c.compute_sla_metrics(now=submit_time + timedelta(hours=25))["is_unacknowledged_24h"] is True

        # Stage 4 (49h unresolved): Approaching SLA Breach warning to officer, admin, super admin & citizen
        s4 = run_sla_monitoring_cycle(now=submit_time + timedelta(hours=49))
        assert code in s4["stage4_approaching_warnings"]
        db.session.refresh(c)
        assert c.sla_status == "approaching_breach"
        assert Notification.query.filter_by(user_id=ids["cit_id"], complaint_id=cid, event_type="approaching_deadline").count() == 1
        assert Notification.query.filter_by(user_id=ids["sa_id"], complaint_id=cid, event_type="approaching_breach").count() == 1

        # Stage 5 (73h unresolved): SLA Breached, high-priority escalation, NEVER auto-resolved
        s5 = run_sla_monitoring_cycle(now=submit_time + timedelta(hours=73))
        assert code in s5["stage5_breach_escalations"]
        db.session.refresh(c)
        assert c.sla_status == "breached"
        assert c.status != "resolved"
        assert c.escalation_level == 2
        assert Notification.query.filter_by(user_id=ids["sa_id"], complaint_id=cid, event_type="sla_breached").count() == 1
        assert Notification.query.filter_by(user_id=ids["cit_id"], complaint_id=cid, event_type="sla_breached").count() == 1

        # Duplicate protection on Stage 5
        s5_dup = run_sla_monitoring_cycle(now=submit_time + timedelta(hours=80))
        assert code not in s5_dup["stage5_breach_escalations"]
        assert Notification.query.filter_by(user_id=ids["sa_id"], complaint_id=cid, event_type="sla_breached").count() == 1

        # Verify escalation history persisted
        stages = {e.stage for e in ComplaintEscalation.query.filter_by(complaint_id=cid).all()}
        assert {"ack_reminder_12h", "ack_escalation_24h", "approaching_48h", "breach_72h"}.issubset(stages)


def test_acknowledge_start_work_resolved_stops_escalation(app, client):
    """Scenarios 3, 8, 11: Timely ack, start work, citizen updates, resolved stops SLA escalation."""
    ids = _ensure_ap_regions_and_users(app)
    cit_headers = _login(client, "citizen.tpt.sla@civicfix.ai", "CitizenPass@123")
    tpt_admin_headers = _login(client, "admin.tpt.sla@civicfix.ai", "AdminPass@12345")

    r = client.post(
        "/api/complaints",
        headers=cit_headers,
        json={
            "title": "Broken water pipe near MR Palli",
            "category": "Water Supply",
            "description": "Pipe leaking continuously onto main street.",
            "latitude": 13.6288,
            "longitude": 79.4192,
            "priority": "high",
        },
    )
    assert r.status_code == 201
    comp = r.get_json()["complaint"]
    cid, code = comp["id"], comp["tracking_code"]

    # Officer acknowledges complaint -> citizen gets update & 12h reminder never fires
    off_email = "officer1.tpt@civicfix.ai" if comp["assigned_officer_id"] == ids["off1_id"] else "officer2.tpt@civicfix.ai"
    off_headers = _login(client, off_email, "OfficerPass@123")

    ack_res = client.post(f"/api/complaints/{code}/acknowledge", headers=off_headers)
    assert ack_res.status_code == 200
    assert ack_res.get_json()["complaint"]["acknowledged_at"] is not None

    start_res = client.post(f"/api/complaints/{code}/start-work", headers=off_headers)
    assert start_res.status_code == 200
    assert start_res.get_json()["complaint"]["status"] == "in_progress"
    assert start_res.get_json()["complaint"]["work_started_at"] is not None

    with app.app_context():
        assert Notification.query.filter_by(user_id=ids["cit_id"], complaint_id=cid, event_type="acknowledged").count() == 1
        assert Notification.query.filter_by(user_id=ids["cit_id"], complaint_id=cid, event_type="in_progress").count() == 1
        c = db.session.get(Complaint, cid)
        res = run_sla_monitoring_cycle(now=c.created_at + timedelta(hours=15))
        assert code not in res["stage2_ack_reminders"]

    # Resolve complaint (admin closes) -> future 72h+ scan must NOT escalate
    resolve_res = client.patch(
        f"/api/admin/complaints/{cid}/status",
        headers=tpt_admin_headers,
        json={"status": "resolved", "resolution_notes": "Replaced leaking joint and pressure tested."},
    )
    assert resolve_res.status_code == 200
    with app.app_context():
        c = db.session.get(Complaint, cid)
        later = run_sla_monitoring_cycle(now=c.created_at + timedelta(hours=96))
        assert code not in later["stage4_approaching_warnings"]
        assert code not in later["stage5_breach_escalations"]


def test_reassignment_and_regional_access_isolation(app, client):
    """Scenarios 9 & 12: Super Admin reassignment preserves history; Chittoor admin blocked from Tirupati."""
    ids = _ensure_ap_regions_and_users(app)
    cit_headers = _login(client, "citizen.tpt.sla@civicfix.ai", "CitizenPass@123")
    sa_headers = _login(client, "sa.sla@civicfix.ai", "SuperPass@12345")
    ctr_admin_headers = _login(client, "admin.ctr.sla@civicfix.ai", "AdminPass@12345")
    tpt_admin_headers = _login(client, "admin.tpt.sla@civicfix.ai", "AdminPass@12345")

    r = client.post(
        "/api/complaints",
        headers=cit_headers,
        json={
            "title": "Road cave-in near SVU Gate",
            "category": "Roads & Potholes",
            "description": "Hazardous depression near college entrance.",
            "latitude": 13.6288,
            "longitude": 79.4192,
            "priority": "normal",
        },
    )
    comp = r.get_json()["complaint"]
    cid, code = comp["id"], comp["tracking_code"]
    original_officer_id = comp["assigned_officer_id"]
    new_officer_id = ids["off2_id"] if original_officer_id == ids["off1_id"] else ids["off1_id"]

    # Super Admin reassigns delayed complaint -> history preserved, responsibility updated
    re_res = client.post(
        f"/api/super-admin/complaints/{code}/reassign",
        headers=sa_headers,
        json={"officer_id": new_officer_id, "note": "Reassigned due to officer workload."},
    )
    assert re_res.status_code == 200
    assert re_res.get_json()["complaint"]["assigned_officer_id"] == new_officer_id

    with app.app_context():
        assigns = ComplaintAssignment.query.filter_by(complaint_id=cid).all()
        assert len(assigns) >= 2
        assert sum(1 for a in assigns if a.is_active) == 1
        active_assign = next(a for a in assigns if a.is_active)
        assert active_assign.officer_id == new_officer_id

    # Regional isolation: Chittoor admin CANNOT view, remind, escalate, or delay-reason Tirupati complaint
    assert client.post(f"/api/admin/complaints/{code}/remind", headers=ctr_admin_headers).status_code == 403
    assert client.post(f"/api/admin/complaints/{code}/escalate", headers=ctr_admin_headers, json={"reason": "Trying cross-region access"}).status_code == 403
    assert client.patch(f"/api/admin/complaints/{code}/delay-reason", headers=ctr_admin_headers, json={"reason": "Unauthorized attempt"}).status_code == 403
    assert client.get(f"/api/admin/sla/overview?municipality_id={ids['tpt_id']}", headers=ctr_admin_headers).status_code == 403

    # Tirupati admin & Super Admin CAN access properly
    tpt_ov = client.get("/api/admin/sla/overview", headers=tpt_admin_headers)
    assert tpt_ov.status_code == 200
    assert tpt_ov.get_json()["kpis"]["total_received"] >= 1

    # Regional admin CANNOT access Super Admin SLA endpoint
    assert client.get("/api/super-admin/sla/overview", headers=tpt_admin_headers).status_code == 403

    # Super Admin overview includes KPIs & scheduler status
    sa_ov = client.get("/api/super-admin/sla/overview", headers=sa_headers)
    assert sa_ov.status_code == 200
    sa_data = sa_ov.get_json()
    assert "resolved_within_2_days" in sa_data["kpis"]
    assert "avg_resolution_hours" in sa_data["kpis"]
    assert "department_pending" in sa_data
    assert "officer_pending" in sa_data
    assert sa_data["external_notifications"]["email_configured"] is False
