"""Geospatial utilities including polygon boundary checks and region validation."""

import math


EARTH_RADIUS_METERS = 6_371_000.0


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_METERS * c


def is_valid_coordinates(lat: float, lon: float) -> bool:
    """Validate WGS84 latitude and longitude bounds."""
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    return -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0


def _point_in_ring(lat: float, lon: float, ring: list) -> bool:
    """Ray-casting point-in-ring check for GeoJSON [lng, lat] coordinate pairs."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    x = float(lon)
    y = float(lat)
    p1x, p1y = float(ring[0][0]), float(ring[0][1])
    for i in range(1, n + 1):
        p2x, p2y = float(ring[i % n][0]), float(ring[i % n][1])
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    else:
                        xinters = p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y
    return inside


def _point_in_polygon_coords(lat: float, lon: float, polygon_coords: list) -> bool:
    """Check if (lat, lon) lies inside a GeoJSON Polygon coordinate list (outer ring minus holes)."""
    if not polygon_coords:
        return False
    outer_ring = polygon_coords[0]
    if not _point_in_ring(lat, lon, outer_ring):
        return False
    for hole_ring in polygon_coords[1:]:
        if _point_in_ring(lat, lon, hole_ring):
            return False
    return True


def point_in_geojson_geometry(lat: float, lon: float, geojson: dict | None) -> bool | None:
    """Return True/False if geojson contains a valid Polygon/MultiPolygon/Feature, else None."""
    if not isinstance(geojson, dict):
        return None
    gtype = geojson.get("type")
    if gtype == "Feature":
        return point_in_geojson_geometry(lat, lon, geojson.get("geometry"))
    if gtype == "FeatureCollection":
        features = geojson.get("features") or []
        results = [point_in_geojson_geometry(lat, lon, f) for f in features]
        valid = [r for r in results if r is not None]
        return any(valid) if valid else None
    if gtype == "Polygon":
        return _point_in_polygon_coords(lat, lon, geojson.get("coordinates") or [])
    if gtype == "MultiPolygon":
        polys = geojson.get("coordinates") or []
        return any(_point_in_polygon_coords(lat, lon, p) for p in polys)
    return None


def compute_bbox_from_radius(center_lat: float, center_lng: float, radius_km: float) -> dict:
    """Approximate bounding box around a WGS84 center and radius in kilometers."""
    lat_delta = radius_km / 111.32
    cos_lat = max(0.1, math.cos(math.radians(center_lat)))
    lng_delta = radius_km / (111.32 * cos_lat)
    return {
        "min_lat": round(center_lat - lat_delta, 6),
        "max_lat": round(center_lat + lat_delta, 6),
        "min_lng": round(center_lng - lng_delta, 6),
        "max_lng": round(center_lng + lng_delta, 6),
    }


def validate_point_in_municipality(lat: float, lon: float, municipality) -> dict:
    """Validate whether (lat, lon) lies within a municipality's authorized service boundary.

    Checks exact GeoJSON polygon first (if configured), then optional bounding box,
    then Haversine distance against center_lat/center_lng/radius_km.
    """
    if not is_valid_coordinates(lat, lon):
        return {
            "is_inside": False,
            "method": "invalid_coordinates",
            "distance_km": None,
            "radius_km": float(municipality.radius_km or 15.0) if municipality else None,
            "message": "Invalid GPS coordinates provided.",
        }

    lat_f = float(lat)
    lon_f = float(lon)
    dist_km = round(
        haversine_meters(lat_f, lon_f, municipality.center_lat, municipality.center_lng) / 1000.0,
        2,
    )
    radius_km = float(municipality.radius_km or 15.0)

    # 1. Exact GeoJSON Polygon/MultiPolygon check
    poly_result = point_in_geojson_geometry(lat_f, lon_f, municipality.boundary_geojson)
    if poly_result is not None:
        return {
            "is_inside": bool(poly_result),
            "method": "gps_polygon",
            "distance_km": dist_km,
            "radius_km": radius_km,
            "message": (
                f"Location verified inside {municipality.name} service boundary."
                if poly_result
                else (
                    f"This location is outside your registered service jurisdiction ({municipality.name}). "
                    f"It is {dist_km} km from the municipal center."
                )
            ),
        }

    # 2. Optional rectangular bounding box check (if explicitly configured)
    if (
        municipality.min_lat is not None
        and municipality.max_lat is not None
        and municipality.min_lng is not None
        and municipality.max_lng is not None
    ):
        in_box = (
            float(municipality.min_lat) <= lat_f <= float(municipality.max_lat)
            and float(municipality.min_lng) <= lon_f <= float(municipality.max_lng)
        )
        if not in_box:
            return {
                "is_inside": False,
                "method": "gps_bbox",
                "distance_km": dist_km,
                "radius_km": radius_km,
                "message": (
                    f"This location is outside your registered service jurisdiction ({municipality.name}). "
                    f"It lies {dist_km} km from the municipal center (permitted radius: {radius_km} km)."
                ),
            }

    # 3. Haversine circular service boundary check
    is_inside = dist_km <= radius_km
    return {
        "is_inside": is_inside,
        "method": "gps_radius",
        "distance_km": dist_km,
        "radius_km": radius_km,
        "message": (
            f"Location verified inside {municipality.name} ({dist_km} km from center, limit {radius_km} km)."
            if is_inside
            else (
                f"This location is outside your registered service jurisdiction ({municipality.name}). "
                f"Detected distance is {dist_km} km from the municipal center (permitted limit: {radius_km} km). "
                "If you have permanently relocated, please submit a Region Change Request in your profile."
            )
        ),
    }
