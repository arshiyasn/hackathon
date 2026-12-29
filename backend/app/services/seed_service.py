"""Idempotent database seed service for Kuppam CivicFix AI."""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import (
    AIVerification,
    Complaint,
    ComplaintStatusHistory,
    Department,
    User,
)

KUPPAM_DEPARTMENTS = [
    {
        "name": "Sanitation Department",
        "slug": "sanitation",
        "description": "Solid waste collection, street sweeping, and public cleanliness across Kuppam wards.",
        "contact_email": "sanitation@kuppam.civicfix.in",
        "contact_phone": "+91-8570-255101",
    },
    {
        "name": "Roads & Transport",
        "slug": "roads-transport",
        "description": "Pothole repairs, asphalt resurfacing, footpaths, and traffic safety signage.",
        "contact_email": "roads@kuppam.civicfix.in",
        "contact_phone": "+91-8570-255102",
    },
    {
        "name": "Water Supply Department",
        "slug": "water-supply",
        "description": "Drinking water pipelines, leak repairs, overhead tanks, and borewell upkeep.",
        "contact_email": "water@kuppam.civicfix.in",
        "contact_phone": "+91-8570-255103",
    },
    {
        "name": "Electricity & Streetlights",
        "slug": "electricity-streetlights",
        "description": "Street lighting maintenance, pole safety, and electrical hazard resolution.",
        "contact_email": "power@kuppam.civicfix.in",
        "contact_phone": "+91-8570-255104",
    },
    {
        "name": "Drainage & Sewage",
        "slug": "drainage-sewage",
        "description": "Open drain desilting, culvert maintenance, manhole covers, and sewage lines.",
        "contact_email": "drainage@kuppam.civicfix.in",
        "contact_phone": "+91-8570-255105",
    },
    {
        "name": "Parks & Public Spaces",
        "slug": "parks-public-spaces",
        "description": "Municipal parks, playgrounds, public squares, and community grounds.",
        "contact_email": "parks@kuppam.civicfix.in",
        "contact_phone": "+91-8570-255106",
    },
]

SAMPLE_COMPLAINTS = [
    {
        "tracking_code": "CF-2026-001",
        "category": "Garbage & Sanitation",
        "dept_slug": "sanitation",
        "title": "Overflowing garbage heap near Kuppam Bus Stand",
        "description": "Uncollected household and market waste has been overflowing onto the main footpath near the Kuppam Bus Stand entrance for two days.",
        "latitude": 12.7488,
        "longitude": 78.3422,
        "address_label": "Kuppam Bus Stand Road, Ward 4",
        "priority": "high",
        "status": "in_progress",
        "days_ago": 3,
        "confidence": 0.94,
    },
    {
        "tracking_code": "CF-2026-002",
        "category": "Roads & Potholes",
        "dept_slug": "roads-transport",
        "title": "Deep pothole near Railway Station Junction",
        "description": "A large pothole on the main asphalt road near the Railway Station Junction is causing severe delays and posing accident risk for two-wheelers.",
        "latitude": 12.7435,
        "longitude": 78.3381,
        "address_label": "Railway Station Junction, Kuppam",
        "priority": "urgent",
        "status": "resolved",
        "days_ago": 18,
        "resolved_after_hours": 22,
        "confidence": 0.92,
    },
    {
        "tracking_code": "CF-2026-003",
        "category": "Water Supply",
        "dept_slug": "water-supply",
        "title": "Drinking water pipe leak near Temple Street",
        "description": "Clean drinking water is leaking continuously from a cracked pipeline valve near the main temple arch road.",
        "latitude": 12.7512,
        "longitude": 78.3465,
        "address_label": "Temple Street, Old Kuppam",
        "priority": "high",
        "status": "assigned",
        "days_ago": 6,
        "confidence": 0.89,
    },
    {
        "tracking_code": "CF-2026-004",
        "category": "Electricity & Streetlights",
        "dept_slug": "electricity-streetlights",
        "title": "Four streetlights out along Palace Road",
        "description": "Streetlights between the primary school and community hall have been dark after sunset for nearly a week.",
        "latitude": 12.7540,
        "longitude": 78.3398,
        "address_label": "Palace Road, Ward 7",
        "priority": "medium",
        "status": "resolved",
        "days_ago": 35,
        "resolved_after_hours": 30,
        "confidence": 0.88,
    },
    {
        "tracking_code": "CF-2026-005",
        "category": "Drainage & Sewage",
        "dept_slug": "drainage-sewage",
        "title": "Blocked stormwater drain flooding Gandhi Nagar lane",
        "description": "Plastic waste and silt have blocked the roadside drain causing foul stagnant water to overflow onto the residential lane.",
        "latitude": 12.7460,
        "longitude": 78.3490,
        "address_label": "Gandhi Nagar 2nd Cross, Kuppam",
        "priority": "urgent",
        "status": "ai_verified",
        "days_ago": 1,
        "confidence": 0.91,
    },
]


def seed_database() -> dict:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    dept_map: dict[str, Department] = {}

    for item in KUPPAM_DEPARTMENTS:
        dept = Department.query.filter_by(slug=item["slug"]).first()
        if not dept:
            dept = Department(**item)
            db.session.add(dept)
            db.session.flush()
        dept_map[item["slug"]] = dept

    # Seed default accounts (for local development/demo only)
    admin = User.query.filter_by(email="admin@civicfix.kuppam.in").first()
    if not admin:
        admin = User(
            full_name="Kuppam Municipal Admin",
            email="admin@civicfix.kuppam.in",
            phone="+91-8570-255000",
            role="admin",
        )
        admin.set_password("Admin@123")
        db.session.add(admin)

    citizen = User.query.filter_by(email="arshiya@civicfix.kuppam.in").first()
    if not citizen:
        citizen = User(
            full_name="Arshiya Begum",
            email="arshiya@civicfix.kuppam.in",
            phone="+91-98480-12345",
            role="citizen",
        )
        citizen.set_password("Citizen@123")
        db.session.add(citizen)

    officer = User.query.filter_by(email="officer@civicfix.kuppam.in").first()
    if not officer:
        officer = User(
            full_name="Kuppam Municipal Officer",
            email="officer@civicfix.kuppam.in",
            phone="+91-8570-255010",
            role="officer",
            designation="Municipal Field Officer",
        )
        officer.set_password("Officer@123")
        db.session.add(officer)
    elif not officer.designation:
        officer.designation = "Municipal Field Officer"

    db.session.flush()

    created_complaints = 0
    for sample in SAMPLE_COMPLAINTS:
        if Complaint.query.filter_by(tracking_code=sample["tracking_code"]).first():
            continue
        created_at = now - timedelta(days=sample["days_ago"])
        resolved_at = (
            created_at + timedelta(hours=sample["resolved_after_hours"])
            if sample.get("resolved_after_hours")
            else None
        )
        dept = dept_map.get(sample["dept_slug"])
        complaint = Complaint(
            tracking_code=sample["tracking_code"],
            citizen_id=citizen.id,
            department_id=dept.id if sample["status"] in ("assigned", "in_progress", "resolved") else None,
            category=sample["category"],
            title=sample["title"],
            description=sample["description"],
            latitude=sample["latitude"],
            longitude=sample["longitude"],
            address_label=sample["address_label"],
            priority=sample["priority"],
            status=sample["status"],
            created_at=created_at,
            updated_at=resolved_at or created_at,
            resolved_at=resolved_at,
            resolution_notes=(
                "Issue inspected and resolved by field team."
                if sample["status"] == "resolved"
                else None
            ),
        )
        db.session.add(complaint)
        db.session.flush()

        db.session.add(
            AIVerification(
                complaint_id=complaint.id,
                engine_mode="seed_hybrid_cv+tfidf",
                is_verified=True,
                confidence_score=sample["confidence"],
                detected_category=sample["category"],
                nlp_predicted_category=sample["category"],
                nlp_confidence=sample["confidence"],
                text_image_match=True,
                is_duplicate=False,
                image_quality_score=0.90,
                suggested_priority=sample["priority"],
                analysis_details={"summary_notes": ["Seeded verified grievance."]},
                verified_at=created_at + timedelta(minutes=2),
            )
        )
        db.session.add(
            ComplaintStatusHistory(
                complaint_id=complaint.id,
                changed_by_user_id=citizen.id,
                status="submitted",
                note="Complaint submitted by citizen.",
                created_at=created_at,
            )
        )
        db.session.add(
            ComplaintStatusHistory(
                complaint_id=complaint.id,
                changed_by_user_id=admin.id,
                status="ai_verified",
                note=f"AI verification completed ({round(sample['confidence'] * 100)}% confidence).",
                created_at=created_at + timedelta(minutes=2),
            )
        )
        if complaint.department_id:
            db.session.add(
                ComplaintStatusHistory(
                    complaint_id=complaint.id,
                    changed_by_user_id=admin.id,
                    status="assigned",
                    note=f"Assigned to {dept.name}.",
                    created_at=created_at + timedelta(minutes=30),
                )
            )
        if sample["status"] == "resolved" and resolved_at:
            db.session.add(
                ComplaintStatusHistory(
                    complaint_id=complaint.id,
                    changed_by_user_id=admin.id,
                    status="resolved",
                    note="Issue resolved and verified on site.",
                    created_at=resolved_at,
                )
            )
        created_complaints += 1

    db.session.commit()
    from app.services.backfill_service import backfill_upgrade_data
    from app.services.region_service import seed_and_backfill_regions

    backfill_stats = backfill_upgrade_data()
    region_stats = seed_and_backfill_regions()
    return {
        "departments": len(dept_map),
        "users": User.query.count(),
        "new_complaints": created_complaints,
        "backfill": backfill_stats,
        "regions": region_stats,
    }
