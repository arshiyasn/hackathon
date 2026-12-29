"""Shared pytest fixtures for CivicFix AI backend tests."""

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app import create_app
from app.extensions import db
from app.models import Department, User


@pytest.fixture()
def app(tmp_path: Path):
    application = create_app("testing")
    application.config.update(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "JWT_SECRET_KEY": "test-jwt-secret-key-for-civicfix-ai-kuppam-2026",
            "SECRET_KEY": "test-secret-key-for-civicfix-ai-kuppam-2026",
        }
    )
    Path(application.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    with application.app_context():
        db.create_all()

        sanitation = Department(
            name="Sanitation Department",
            slug="sanitation",
            description="Waste collection and cleanliness.",
        )
        roads = Department(
            name="Roads & Transport",
            slug="roads-transport",
            description="Pothole and road repairs.",
        )
        db.session.add_all([sanitation, roads])

        admin = User(
            full_name="Test Admin",
            email="admin@test.local",
            role="admin",
        )
        admin.set_password("Admin@123")

        citizen = User(
            full_name="Test Citizen",
            email="citizen@test.local",
            role="citizen",
        )
        citizen.set_password("Citizen@123")

        other_citizen = User(
            full_name="Other Citizen",
            email="other@test.local",
            role="citizen",
        )
        other_citizen.set_password("Other@123")

        db.session.add_all([admin, citizen, other_citizen])
        db.session.commit()

        yield application

        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _login_headers(client, email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_json()
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client):
    return _login_headers(client, "admin@test.local", "Admin@123")


@pytest.fixture()
def citizen_headers(client):
    return _login_headers(client, "citizen@test.local", "Citizen@123")


@pytest.fixture()
def other_citizen_headers(client):
    return _login_headers(client, "other@test.local", "Other@123")


def make_test_image_bytes(
    width: int = 320,
    height: int = 240,
    seed: int = 42,
    brightness: int = 128,
    blurry: bool = False,
) -> io.BytesIO:
    """Create a synthetic textured JPEG image with controlled quality."""
    rng = np.random.default_rng(seed)
    if blurry:
        arr = np.full((height, width, 3), brightness, dtype=np.uint8)
        arr[: height // 2, :, 0] = min(255, brightness + 15)
    else:
        base = rng.normal(loc=brightness, scale=55, size=(height, width, 3))
        # Add structured stripes/grid so pHash & Laplacian sharpness are high
        y, x = np.indices((height, width))
        pattern = ((x // 16 + y // 16) % 2) * 80 - 40
        arr = np.clip(base + pattern[:, :, None], 0, 255).astype(np.uint8)

    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    buf.seek(0)
    return buf
