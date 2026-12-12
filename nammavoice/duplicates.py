# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
"""Duplicate detection: how many other open complaints report the same problem nearby."""
import math
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from nammavoice.followup import ComplaintDraft, LocationData
from nammavoice.storage import list_open_complaints

NEARBY_METERS = 150
WINDOW_DAYS = 30
MIN_LANDMARK_CHARS = 4


def distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _norm(text: Optional[str]) -> str:
    words = re.findall(r"[\w]+", (text or "").lower())
    return " ".join(w for w in words if w not in {"the", "near", "at", "of"})


def same_place(a: LocationData, b: LocationData) -> bool:
    if None not in (a.latitude, a.longitude, b.latitude, b.longitude):
        return distance_meters(a.latitude, a.longitude, b.latitude, b.longitude) <= NEARBY_METERS
    na, nb = _norm(a.landmark), _norm(b.landmark)
    if len(na) < MIN_LANDMARK_CHARS or len(nb) < MIN_LANDMARK_CHARS:
        return False
    return na == nb or na in nb or nb in na


def count_similar(draft: ComplaintDraft, now: Optional[datetime] = None) -> int:
    """Open, real (non-sample) complaints of the same category at the same place."""
    if not draft.category or draft.category == "unknown" or not draft.location.has_valid_location():
        return 0
    since = (now or datetime.now(timezone.utc)) - timedelta(days=WINDOW_DAYS)
    return sum(
        1
        for item in list_open_complaints(draft.category, since)
        if same_place(draft.location, item.location)
    )
