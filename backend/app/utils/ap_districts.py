"""Official 26 districts of Andhra Pradesh, India (deduplicated)."""

FIXED_COUNTRY = "India"
FIXED_STATE = "Andhra Pradesh"

# Verified against the official Andhra Pradesh 26-district administrative structure (ap.gov.in / S3WaaS).
# Note: "Manyam" and "Parvathipuram Manyam" refer to the same district; "YSR Kadapa" completes the 26 districts.
ANDHRA_PRADESH_DISTRICTS: tuple[str, ...] = (
    "Alluri Sitharama Raju",
    "Anakapalli",
    "Ananthapuramu",
    "Annamayya",
    "Bapatla",
    "Chittoor",
    "Dr. B. R. Ambedkar Konaseema",
    "East Godavari",
    "Eluru",
    "Guntur",
    "Kakinada",
    "Krishna",
    "Kurnool",
    "Nandyal",
    "NTR",
    "Palnadu",
    "Parvathipuram Manyam",
    "Prakasam",
    "Sri Potti Sriramulu Nellore",
    "Sri Sathya Sai",
    "Srikakulam",
    "Tirupati",
    "Visakhapatnam",
    "Vizianagaram",
    "West Godavari",
    "YSR Kadapa",
)

_NORMALIZED_DISTRICT_MAP: dict[str, str] = {
    d.lower(): d for d in ANDHRA_PRADESH_DISTRICTS
}


def canonical_ap_district(name: str | None) -> str | None:
    """Return the official canonical district name if valid in Andhra Pradesh, else None."""
    if not name or not str(name).strip():
        return None
    cleaned = " ".join(str(name).strip().split())
    return _NORMALIZED_DISTRICT_MAP.get(cleaned.lower())


def is_valid_ap_district(name: str | None) -> bool:
    """Return True if name matches one of the 26 official districts of Andhra Pradesh."""
    return canonical_ap_district(name) is not None
