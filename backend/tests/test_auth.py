"""Tests for health endpoint, JWT auth, profile updates, and RBAC."""


def test_health_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert "ai_capabilities" in data


def test_register_citizen_success(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Kuppam Resident",
            "email": "resident@kuppam.in",
            "password": "Password@123",
            "phone": "9876543210",
        },
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["user"]["role"] == "citizen"
    assert data["user"]["email"] == "resident@kuppam.in"
    assert "password_hash" not in data["user"]
    assert data["access_token"]
    assert data["refresh_token"]


def test_register_duplicate_email_rejected(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Dup User",
            "email": "citizen@test.local",
            "password": "Password@123",
        },
    )
    assert resp.status_code == 409


def test_login_invalid_credentials(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "citizen@test.local", "password": "WrongPassword"},
    )
    assert resp.status_code == 401


def test_get_and_update_profile(client, citizen_headers):
    get_resp = client.get("/api/auth/me", headers=citizen_headers)
    assert get_resp.status_code == 200
    assert get_resp.get_json()["user"]["email"] == "citizen@test.local"

    upd_resp = client.put(
        "/api/auth/me",
        headers=citizen_headers,
        json={"full_name": "Updated Citizen Name", "phone": "+91-90000-11111"},
    )
    assert upd_resp.status_code == 200
    user = upd_resp.get_json()["user"]
    assert user["full_name"] == "Updated Citizen Name"
    assert user["phone"] == "+91-90000-11111"


def test_refresh_token_issues_new_access_token(client):
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "citizen@test.local", "password": "Citizen@123"},
    )
    refresh_token = login_resp.get_json()["refresh_token"]
    resp = client.post(
        "/api/auth/refresh",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["access_token"]


def test_rbac_blocks_citizen_from_admin_endpoints(client, citizen_headers):
    assert client.get("/api/admin/dashboard", headers=citizen_headers).status_code == 403
    assert (
        client.post(
            "/api/departments",
            headers=citizen_headers,
            json={"name": "Unauthorized Dept"},
        ).status_code
        == 403
    )


def test_login_expected_role_match_and_mismatch_rejected(client, app):
    from app.extensions import db
    from app.models import User

    with app.app_context():
        if not User.query.filter_by(email="officer@test.local").first():
            officer = User(
                full_name="Test Officer",
                email="officer@test.local",
                role="officer",
            )
            officer.set_password("Officer@123")
            db.session.add(officer)
            db.session.commit()

    # Matching roles succeed
    for email, password, role in [
        ("citizen@test.local", "Citizen@123", "citizen"),
        ("officer@test.local", "Officer@123", "officer"),
        ("admin@test.local", "Admin@123", "admin"),
    ]:
        ok = client.post(
            "/api/auth/login",
            json={"email": email, "password": password, "expected_role": role},
        )
        assert ok.status_code == 200, ok.get_json()
        assert ok.get_json()["user"]["role"] == role

    # Mismatched roles are rejected with 403 and issue no tokens
    for email, password, wrong_role in [
        ("citizen@test.local", "Citizen@123", "admin"),
        ("citizen@test.local", "Citizen@123", "officer"),
        ("officer@test.local", "Officer@123", "admin"),
        ("officer@test.local", "Officer@123", "citizen"),
        ("admin@test.local", "Admin@123", "citizen"),
        ("admin@test.local", "Admin@123", "officer"),
    ]:
        bad = client.post(
            "/api/auth/login",
            json={"email": email, "password": password, "expected_role": wrong_role},
        )
        assert bad.status_code == 403, f"Expected 403 for {email} as {wrong_role}"
        data = bad.get_json()
        assert "access_token" not in data
        assert "role mismatch" in data["error"].lower()


def test_missing_jwt_returns_consistent_error_key(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
    data = resp.get_json()
    assert "error" in data


def test_production_config_rejects_weak_secrets(monkeypatch):
    import pytest
    from app import create_app

    monkeypatch.setenv("SECRET_KEY", "dev-only-change-secret-key")
    monkeypatch.setenv("JWT_SECRET_KEY", "short")
    with pytest.raises(RuntimeError):
        create_app("production")


def test_upload_rejects_gif_disguised_as_jpg(client, citizen_headers):
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(100, 150, 200)).save(buf, format="GIF")
    buf.seek(0)

    resp = client.post(
        "/api/complaints",
        headers=citizen_headers,
        data={
            "title": "Spoofed gif upload test",
            "category": "Water Supply",
            "description": "Testing upload format enforcement against renamed GIF file.",
            "latitude": "12.7488",
            "longitude": "78.3422",
            "image": (buf, "fake.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    assert "unsupported image format" in resp.get_json()["error"].lower()


def test_cors_allows_production_vercel_origins_and_preflight(client):
    allowed_origins = [
        "https://frontend-arshiya15.vercel.app",
        "https://frontend-vert-iota-6rb3lo5z7e.vercel.app",
    ]
    for origin in allowed_origins:
        get_resp = client.get("/api/health", headers={"Origin": origin})
        assert get_resp.status_code == 200
        assert get_resp.headers.get("Access-Control-Allow-Origin") == origin

        preflight = client.options(
            "/api/public/stats",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type,x-active-region-id",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("Access-Control-Allow-Origin") == origin
        allow_headers = (preflight.headers.get("Access-Control-Allow-Headers") or "").lower()
        assert "authorization" in allow_headers
        assert "content-type" in allow_headers
        assert "x-active-region-id" in allow_headers

    blocked_resp = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert blocked_resp.headers.get("Access-Control-Allow-Origin") is None

