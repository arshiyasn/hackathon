"""Tests for real cryptographic Google ID token OAuth authentication & role safety."""

import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from app.models import User
from app.services import google_auth

TEST_CLIENT_ID = "1234567890-civicfixkuppam.apps.googleusercontent.com"
TEST_KID = "test-google-key-1"


@pytest.fixture()
def google_keypair(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_jwk = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    public_jwk["kid"] = TEST_KID
    public_jwk["use"] = "sig"
    public_jwk["alg"] = "RS256"

    monkeypatch.setattr(
        google_auth,
        "_fetch_google_jwks",
        lambda force_refresh=False: {"keys": [public_jwk]},
    )

    def sign_token(**overrides):
        now = int(time.time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": TEST_CLIENT_ID,
            "sub": "google-sub-10001",
            "email": "google.citizen@gmail.com",
            "email_verified": True,
            "name": "Google Verified Citizen",
            "iat": now,
            "exp": now + 3600,
        }
        claims.update(overrides)
        return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": TEST_KID})

    return sign_token


def test_google_auth_unconfigured_state(client, app):
    app.config["GOOGLE_CLIENT_ID"] = ""
    cfg = client.get("/api/auth/google/config")
    assert cfg.status_code == 200
    assert cfg.get_json() == {"configured": False, "client_id": None}

    resp = client.post("/api/auth/google", json={"credential": "anything"})
    assert resp.status_code == 503
    assert resp.get_json()["configured"] is False
    assert "not configured" in resp.get_json()["error"].lower()

    # Placeholder value must also be treated as unconfigured
    app.config["GOOGLE_CLIENT_ID"] = "your-google-oauth-client-id.apps.googleusercontent.com"
    assert client.get("/api/auth/google/config").get_json()["configured"] is False
    assert client.post("/api/auth/google", json={"credential": "anything"}).status_code == 503


def test_google_auth_registers_citizen_and_prevents_role_escalation(
    client, app, google_keypair
):
    app.config["GOOGLE_CLIENT_ID"] = TEST_CLIENT_ID
    cfg = client.get("/api/auth/google/config").get_json()
    assert cfg == {"configured": True, "client_id": TEST_CLIENT_ID}

    token = google_keypair()

    # Attempting to register as admin/officer via expected_role must be rejected
    blocked = client.post(
        "/api/auth/google",
        json={"credential": token, "expected_role": "admin"},
    )
    assert blocked.status_code == 403

    # Valid citizen sign-up (even if caller sneaks in a role field, it is ignored)
    created = client.post(
        "/api/auth/google",
        json={"credential": token, "expected_role": "citizen", "role": "admin"},
    )
    assert created.status_code == 201, created.get_json()
    body = created.get_json()
    assert body["is_new_user"] is True
    assert body["user"]["role"] == "citizen"
    assert body["user"]["email"] == "google.citizen@gmail.com"
    assert body["access_token"]

    # Subsequent sign-in logs into the SAME user without creating duplicates
    again = client.post(
        "/api/auth/google",
        json={"credential": token, "expected_role": "citizen"},
    )
    assert again.status_code == 200
    assert again.get_json()["is_new_user"] is False
    assert again.get_json()["user"]["id"] == body["user"]["id"]
    with app.app_context():
        assert User.query.filter_by(email="google.citizen@gmail.com").count() == 1

    # Different Google subject ID trying to hijack the same email is rejected
    hijack_token = google_keypair(sub="google-sub-ATTACKER-999")
    hijack = client.post(
        "/api/auth/google",
        json={"credential": hijack_token, "expected_role": "citizen"},
    )
    assert hijack.status_code == 403

    # Existing privileged admin account cannot be silently linked via Google email
    admin_email_token = google_keypair(sub="google-sub-admin-try", email="admin@test.local")
    adm_resp = client.post(
        "/api/auth/google",
        json={"credential": admin_email_token, "expected_role": "admin"},
    )
    assert adm_resp.status_code == 403


def test_google_auth_rejects_invalid_tokens(client, app, google_keypair):
    app.config["GOOGLE_CLIENT_ID"] = TEST_CLIENT_ID

    assert client.post("/api/auth/google", json={"credential": "not-a-jwt"}).status_code == 401
    assert (
        client.post(
            "/api/auth/google", json={"credential": google_keypair(email_verified=False)}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/google",
            json={"credential": google_keypair(aud="wrong-client-id.apps.googleusercontent.com")},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/google",
            json={"credential": google_keypair(iss="https://evil.example.com")},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/google",
            json={
                "credential": google_keypair(
                    iat=int(time.time()) - 7200, exp=int(time.time()) - 3600
                )
            },
        ).status_code
        == 401
    )
