"""Which Bengaluru city corporation (GBA zone) a location falls in.

The Greater Bengaluru Authority splits the city into five corporations. A complaint about roads,
garbage, streetlights or storm drains goes to the corporation that covers the place.

**[VERIFY] The data below is approximate.** Centroids are rough and the locality list is not an
official ward map. Replace both with the official ward-to-corporation table before any real use.
Resolution order: a spoken or typed place name that matches a known locality wins, because it is
the more precise signal; otherwise GPS picks the nearest corporation centre. Outside the Bengaluru
area, or with no usable location, there is no zone and the citywide desk handles it.
"""
import math
import re
from typing import Optional

from pydantic import BaseModel


class ZoneInfo(BaseModel):
    code: str
    short: str
    name: str


ZONES: dict[str, ZoneInfo] = {
    "central": ZoneInfo(code="central", short="Central", name="Bengaluru Central City Corporation"),
    "east": ZoneInfo(code="east", short="East", name="Bengaluru East City Corporation"),
    "north": ZoneInfo(code="north", short="North", name="Bengaluru North City Corporation"),
    "south": ZoneInfo(code="south", short="South", name="Bengaluru South City Corporation"),
    "west": ZoneInfo(code="west", short="West", name="Bengaluru West City Corporation"),
}

# Approximate centre of each corporation (latitude, longitude).
ZONE_CENTRES: dict[str, tuple[float, float]] = {
    "central": (12.9750, 77.5950),
    "east": (12.9850, 77.7000),
    "north": (13.0600, 77.5900),
    "south": (12.9000, 77.5900),
    "west": (12.9800, 77.5200),
}

# Beyond this distance from every centre the point is treated as outside Bengaluru.
MAX_ZONE_KM = 30.0

# Well-known localities, lower case. Approximate. Matched as whole words or phrases.
ZONE_LOCALITIES: dict[str, list[str]] = {
    "central": [
        "mg road", "shivajinagar", "majestic", "kempegowda", "cubbon park", "chickpet",
        "gandhinagar", "richmond", "ulsoor", "vasanth nagar", "city market",
    ],
    "east": [
        "indiranagar", "whitefield", "kr puram", "marathahalli", "mahadevapura", "cv raman nagar",
        "domlur", "hoodi", "bellandur", "varthur", "brookefield", "kadugodi",
    ],
    "north": [
        "yelahanka", "hebbal", "jalahalli", "peenya", "rt nagar", "sanjaynagar", "dasarahalli",
        "kodigehalli", "thanisandra", "jakkur", "nagawara", "hennur",
    ],
    "south": [
        "jayanagar", "jp nagar", "koramangala", "btm", "hsr layout", "banashankari",
        "electronic city", "bommanahalli", "bannerghatta", "basavanagudi", "wilson garden",
        "madiwala", "arekere",
    ],
    "west": [
        "rajajinagar", "malleshwaram", "malleswaram", "vijayanagar", "yeshwanthpur", "kengeri",
        "basaveshwaranagar", "nagarbhavi", "rajarajeshwari nagar", "rr nagar", "mahalakshmi layout",
    ],
}


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _normalise(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def zone_from_text(*texts: Optional[str]) -> Optional[ZoneInfo]:
    """Zone for the first known locality named in a landmark or area."""
    for raw in texts:
        if not raw:
            continue
        haystack = f" {_normalise(raw)} "
        for code, names in ZONE_LOCALITIES.items():
            if any(f" {name} " in haystack for name in names):
                return ZONES[code]
    return None


def zone_from_coords(latitude: float, longitude: float) -> Optional[ZoneInfo]:
    """Nearest corporation centre, or None when the point is not in the Bengaluru area."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None
    code, dist = min(
        ((c, _distance_km(latitude, longitude, lat, lon)) for c, (lat, lon) in ZONE_CENTRES.items()),
        key=lambda pair: pair[1],
    )
    return ZONES[code] if dist <= MAX_ZONE_KM else None


def resolve_zone(
    landmark: Optional[str],
    area: Optional[str],
    latitude: Optional[float],
    longitude: Optional[float],
) -> Optional[ZoneInfo]:
    named = zone_from_text(landmark, area)
    if named:
        return named
    if latitude is not None and longitude is not None:
        return zone_from_coords(latitude, longitude)
    return None
