"""Which Bengaluru city corporation and ward a place falls in.

The Greater Bengaluru Authority (GBA) splits the city into five corporations, 369 wards in all.
Complaints about roads, garbage, streetlights or storm drains go to the corporation (and ward)
that covers the place.

Data (both supplied by the team):
- ``data/gba_wards.csv``: Corporation > Zone > Division > Sub-division > Ward names, parent cells
  blank on following rows.
- ``data/ward_boundaries.json``: a boundary polygon for each of the 369 wards, converted from
  ``data-source/wards_bengaluru_gba.bbox.parquet`` by ``scripts/build_ward_boundaries.py``.
Both agree on the wards checked (Shivajinagar, Indiranagar, ...). **[VERIFY] neither has been
checked against an official source beyond those spot checks.**

How a place is resolved, in order:
1. GPS, if given: the point is tested against the ward polygons. A GPS fix is more precise than
   a place name, so it wins when both are present.
2. A spoken or typed place name is matched against ward, sub-division, division and zone names,
   most specific first. A name shared by several corporations is skipped, never guessed. A
   division name gives the corporation but not the ward.
3. GPS that is in no ward polygon but is near Bengaluru: the nearest corporation centre. This is
   **approximate** (corporation only) and can be wrong near borders.
4. Otherwise there is no zone and the citywide desk handles it.
"""
import csv
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

DATA_PATH = Path(__file__).resolve().parent / "data" / "gba_wards.csv"
BOUNDARIES_PATH = Path(__file__).resolve().parent / "data" / "ward_boundaries.json"


class ZoneInfo(BaseModel):
    code: str
    short: str
    name: str
    # Set only when the place was matched to a named ward.
    ward_no: Optional[int] = None
    ward_name: Optional[str] = None
    division: Optional[str] = None


ZONES: dict[str, ZoneInfo] = {
    "central": ZoneInfo(code="central", short="Central", name="Bengaluru Central City Corporation"),
    "east": ZoneInfo(code="east", short="East", name="Bengaluru East City Corporation"),
    "north": ZoneInfo(code="north", short="North", name="Bengaluru North City Corporation"),
    "south": ZoneInfo(code="south", short="South", name="Bengaluru South City Corporation"),
    "west": ZoneInfo(code="west", short="West", name="Bengaluru West City Corporation"),
}

# Approximate centre of each corporation (latitude, longitude), used only for GPS.
ZONE_CENTRES: dict[str, tuple[float, float]] = {
    "central": (12.9750, 77.5950),
    "east": (12.9850, 77.7000),
    "north": (13.0600, 77.5900),
    "south": (12.9000, 77.5900),
    "west": (12.9800, 77.5200),
}

# Beyond this distance from every centre the point is treated as outside Bengaluru.
MAX_ZONE_KM = 30.0

# Spelling variants made equal before matching (Nagar / Nagara).
_WORD_FIXES = {"nagara": "nagar"}
_MIN_PHRASE_CHARS = 3

# Most specific first: a ward name beats a division name.
_LEVELS = ("ward", "subdivision", "division", "zone")


def _normalise(text: str) -> str:
    words = [_WORD_FIXES.get(w, w) for w in re.findall(r"\w+", text.lower())]
    return " ".join(words)


class _Phrase(BaseModel):
    level: int
    corporations: set[str]
    ward_no: Optional[int] = None
    ward_name: Optional[str] = None
    division: Optional[str] = None
    # For a sub-division, division or zone name: the wards inside it, in file order.
    wards: list[str] = []


@lru_cache(maxsize=1)
def _load() -> tuple[dict[str, _Phrase], dict[tuple[str, int], tuple[str, Optional[str]]]]:
    """(name -> place, (corporation, ward no) -> (ward name, division)) from the CSV.

    Both are empty if the data file is missing; the app then falls back to coarse GPS routing.
    """
    index: dict[str, _Phrase] = {}
    wards: dict[tuple[str, int], tuple[str, Optional[str]]] = {}
    members: dict[tuple[str, int], list[str]] = {}
    if not DATA_PATH.exists():
        return index, wards
    cur: dict[str, str] = {}
    with DATA_PATH.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            # A new value at one level clears the blank-inherited levels below it.
            order = ["Corporation", "Zone", "Division", "Sub-division"]
            for i, key in enumerate(order):
                if (row[key] or "").strip():
                    cur[key] = row[key].strip()
                    for lower in order[i + 1:]:
                        if not (row[lower] or "").strip():
                            cur.pop(lower, None)
            corp = cur.get("Corporation", "").lower()
            if corp not in ZONES:
                continue
            division = cur.get("Division")
            try:
                ward_no: Optional[int] = int(row["Ward no"])
            except (TypeError, ValueError):
                ward_no = None
            if ward_no is not None:
                wards[(corp, ward_no)] = (row["Ward name"].strip(), division)
            names = [
                (0, row["Ward name"]),
                (1, cur.get("Sub-division")),
                (2, division),
                (3, cur.get("Zone")),
            ]
            for level, name in names:
                phrase = _normalise(name or "")
                if len(phrase) < _MIN_PHRASE_CHARS:
                    continue
                fresh = _Phrase(
                    level=level,
                    corporations={corp},
                    ward_no=ward_no if level == 0 else None,
                    ward_name=row["Ward name"].strip() if level == 0 else None,
                    # A zone spans several divisions, so none is named for a zone-level match.
                    division=division if level < 3 else None,
                )
                entry = index.get(phrase)
                if entry is None:
                    index[phrase] = fresh
                elif level < entry.level:
                    # The same name is also a more specific place (the ward Shivajinagar inside
                    # the Shivajinagar division): keep the more specific one.
                    fresh.corporations |= entry.corporations
                    index[phrase] = fresh
                else:
                    entry.corporations.add(corp)
                if level > 0:
                    # Wards inside this exact kind of unit (a division's, not its zone's).
                    inside = members.setdefault((phrase, level), [])
                    if row["Ward name"].strip() not in inside:
                        inside.append(row["Ward name"].strip())
    for phrase, entry in index.items():
        entry.wards = members.get((phrase, entry.level), [])
    return index, wards


def _index() -> dict[str, _Phrase]:
    return _load()[0]


def _match_text(raw: str) -> Optional[tuple[ZoneInfo, _Phrase]]:
    """Best place named in one text: most specific level, then longest name. Ambiguous skipped."""
    index = _index()
    haystack = f" {_normalise(raw)} "
    hits = [(p.level, -len(phrase), phrase) for phrase, p in index.items() if f" {phrase} " in haystack]
    for _, _, phrase in sorted(hits):
        found = index[phrase]
        if len(found.corporations) != 1:
            continue  # the same name exists in several corporations: do not guess
        zone = ZONES[next(iter(found.corporations))]
        return (
            zone.model_copy(
                update={
                    "ward_no": found.ward_no,
                    "ward_name": found.ward_name,
                    "division": found.division,
                }
            ),
            found,
        )
    return None


def zone_from_text(*texts: Optional[str]) -> Optional[ZoneInfo]:
    """Corporation (and ward, when named) from place names; a text that names a ward wins."""
    matches = [m for m in (_match_text(t) for t in texts if t) if m]
    for zone, _ in matches:
        if zone.ward_no is not None:
            return zone
    return matches[0][0] if matches else None


def ward_choices(*texts: Optional[str]) -> list[str]:
    """Wards the user could mean, when the text names an area wider than one ward.

    Empty when a ward is already named, nothing is recognised, or the area is a single ward.
    """
    matches = [m for m in (_match_text(t) for t in texts if t) if m]
    if not matches or any(z.ward_no is not None for z, _ in matches):
        return []
    wards = matches[0][1].wards
    return list(wards) if len(wards) > 1 else []


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@lru_cache(maxsize=1)
def _boundaries() -> list[dict]:
    """Ward polygons (empty if the file is missing). Each: corporation, number, bbox, polygons."""
    if not BOUNDARIES_PATH.exists():
        return []
    with BOUNDARIES_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)["wards"]


def _in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Ray casting: is the point inside this closed ring (odd number of edge crossings)."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _in_polygon(lon: float, lat: float, rings: list[list[list[float]]]) -> bool:
    """Outer ring plus holes: crossing all rings an odd number of times means inside."""
    return sum(_in_ring(lon, lat, ring) for ring in rings) % 2 == 1


def ward_from_coords(latitude: float, longitude: float) -> Optional[ZoneInfo]:
    """The ward whose boundary contains the point, or None if it is in no ward."""
    for ward in _boundaries():
        xmin, ymin, xmax, ymax = ward["bbox"]
        if not (xmin <= longitude <= xmax and ymin <= latitude <= ymax):
            continue
        if any(_in_polygon(longitude, latitude, rings) for rings in ward["polys"]):
            corp = ward["c"]
            if corp not in ZONES:
                continue
            # Names come from the CSV so a ward is called the same however it was found.
            name, division = _load()[1].get((corp, ward["n"]), (ward["name"], None))
            return ZONES[corp].model_copy(
                update={"ward_no": ward["n"], "ward_name": name, "division": division}
            )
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
    has_gps = latitude is not None and longitude is not None
    if has_gps and -90 <= latitude <= 90 and -180 <= longitude <= 180:
        exact = ward_from_coords(latitude, longitude)
        if exact:
            return exact
    named = zone_from_text(landmark, area)
    if named:
        return named
    return zone_from_coords(latitude, longitude) if has_gps else None
