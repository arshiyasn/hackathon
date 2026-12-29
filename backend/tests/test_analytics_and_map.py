"""Tests for GeoJSON map API, department CRUD, and DB-driven analytics."""


def test_geojson_map_endpoint_requires_authorized_role(
    client, citizen_headers, admin_headers
):
    client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Water leak near hospital road",
            "category": "Water Supply",
            "description": "Drinking water pipeline leaking heavily near hospital junction.",
            "latitude": 12.7495,
            "longitude": 78.3410,
        },
    )
    # Unauthenticated and citizen access must be blocked
    assert client.get("/api/complaints/map").status_code == 401
    assert client.get("/api/complaints/map", headers=citizen_headers).status_code == 403

    resp = client.get("/api/complaints/map", headers=admin_headers)
    assert resp.status_code == 200
    geo = resp.get_json()
    assert geo["type"] == "FeatureCollection"
    assert geo["metadata"]["count"] == 1
    feature = geo["features"][0]
    assert feature["type"] == "Feature"
    assert feature["geometry"]["type"] == "Point"
    # RFC 7946 order: [longitude, latitude]
    assert feature["geometry"]["coordinates"] == [78.341, 12.7495]
    assert feature["properties"]["category"] == "Water Supply"


def test_public_and_citizen_dashboard_stats(client, citizen_headers):
    client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Overflowing drain near school",
            "category": "Drainage & Sewage",
            "description": "Blocked stormwater drain overflowing sewage water onto lane.",
            "latitude": 12.7470,
            "longitude": 78.3450,
        },
    )
    pub = client.get("/api/public/stats").get_json()
    assert pub["total_complaints"] == 1
    assert pub["active_departments"] == 2

    dash = client.get("/api/dashboard/citizen", headers=citizen_headers).get_json()
    assert dash["stats"]["total"] == 1
    assert len(dash["recent_complaints"]) == 1


def test_admin_dashboard_analytics_and_department_crud(client, citizen_headers, admin_headers):
    created = client.post(
        "/api/complaints",
        headers=citizen_headers,
        json={
            "title": "Park bench broken",
            "category": "Parks & Public Spaces",
            "description": "Public park benches broken swings rusted unsafe for children.",
            "latitude": 12.7520,
            "longitude": 78.3440,
        },
    )
    cid = created.get_json()["complaint"]["id"]
    client.patch(
        f"/api/admin/complaints/{cid}/status",
        headers=admin_headers,
        json={"status": "resolved", "note": "Repaired."},
    )

    dept_resp = client.post(
        "/api/departments",
        headers=admin_headers,
        json={
            "name": "Parks & Public Spaces",
            "description": "Parks and playgrounds upkeep.",
        },
    )
    assert dept_resp.status_code == 201
    dept_id = dept_resp.get_json()["department"]["id"]

    upd_resp = client.put(
        f"/api/departments/{dept_id}",
        headers=admin_headers,
        json={"contact_phone": "+91-8570-255999"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.get_json()["department"]["contact_phone"] == "+91-8570-255999"

    admin_dash = client.get("/api/admin/dashboard", headers=admin_headers).get_json()
    assert admin_dash["kpis"]["total_complaints"] == 1
    assert admin_dash["kpis"]["resolved_complaints"] == 1
    assert admin_dash["kpis"]["resolution_rate"] == 100.0
    assert len(admin_dash["trends"]["labels"]) == 6
    assert admin_dash["ai_metrics"]["total_runs"] == 1
