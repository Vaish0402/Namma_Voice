# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.departments import lookup_department
from nammavoice.priority import compute_priority
from nammavoice.zones import ZONES, resolve_zone, zone_from_coords, zone_from_text

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("NAMMAVOICE_SEED", "0")


def analyze(text, landmark=None, **extra):
    body = {"transcript": text, "language": "en", "manual_landmark": landmark, **extra}
    return client.post("/api/analyze", json=body).json()


# ---- zones ----

def test_known_locality_resolves():
    assert zone_from_text("near Jayanagar bus stop").code == "south"
    assert zone_from_text("Indiranagar metro").code == "east"


def test_locality_match_is_whole_word():
    # "btm" must not match inside another word
    assert zone_from_text("subtmark road") is None


def test_gps_picks_nearest_and_rejects_far_points():
    assert zone_from_coords(13.06, 77.59).code == "north"
    assert zone_from_coords(28.61, 77.20) is None  # Delhi
    assert zone_from_coords(999, 999) is None


def test_name_beats_gps_and_none_without_location():
    assert resolve_zone("Jayanagar", None, 13.06, 77.59).code == "south"
    assert resolve_zone(None, None, None, None) is None


def test_only_city_corporation_work_is_zoned():
    z = ZONES["south"]
    assert lookup_department("pothole", z).zone == "South"
    assert "South" in lookup_department("pothole", z).agency_name
    assert lookup_department("water_leak", z).zone is None  # BWSSB is citywide
    assert lookup_department("pothole").zone is None


def test_analyze_routes_to_zone_and_says_it():
    d = analyze("pothole on my road", "Jayanagar 4th block")
    assert d["department"]["zone"] == "South"
    assert "South city corporation" in d["spoken_summary"]


def test_unknown_place_falls_back_to_citywide_desk():
    d = analyze("pothole on my road", "some unknown lane")
    assert d["department"]["zone"] is None


# ---- priority ----

def test_hazardous_urgent_with_danger_words_is_critical():
    p = compute_priority("pothole", "high", "huge pothole near school, accident risk")
    assert p.level == "critical" and "danger" in p.reasons


def test_minor_garbage_is_low_and_resolved_is_closed():
    assert compute_priority("garbage", "low", "small").level == "low"
    assert compute_priority("pothole", "high", "x", resolved=True).level == "closed"


def test_duplicates_and_overdue_raise_score_with_caps():
    base = compute_priority("garbage", "medium", "x").score
    assert compute_priority("garbage", "medium", "x", similar_count=2).score == base + 10
    assert compute_priority("garbage", "medium", "x", similar_count=50).score == base + 20
    overdue = compute_priority("garbage", "medium", "x", age_hours=100, sla_hours=24)
    assert overdue.score == base + 20 and "overdue" in overdue.reasons
    assert compute_priority("pothole", "high", "danger", similar_count=99, age_hours=999, sla_hours=1).score <= 100


def test_negative_similar_count_is_ignored():
    assert compute_priority("garbage", "medium", "x", similar_count=-5).score == compute_priority("garbage", "medium", "x").score


def test_draft_carries_priority_and_critical_is_spoken():
    d = analyze("urgent dangerous pothole near the school", "Jayanagar school")
    assert d["priority"]["level"] == "critical"
    assert "urgent" in d["spoken_summary"]


def test_confirm_ignores_client_supplied_duplicate_count():
    d = analyze("garbage not collected", "Koramangala park")
    honest_score = d["priority"]["score"]  # nobody else has reported it yet
    d["similar_count"] = 99
    c = client.post("/api/complaints/confirm", json={"draft": d}).json()
    assert c["priority"]["score"] == honest_score


def test_queue_sorted_by_priority_and_excludes_resolved():
    client.post("/api/complaints/confirm", json={"draft": analyze("small garbage", "Hebbal lane")})
    hot = client.post(
        "/api/complaints/confirm",
        json={"draft": analyze("urgent dangerous pothole near school", "Jayanagar school")},
    ).json()
    queue = client.get("/api/complaints?sort=priority").json()
    assert queue[0]["reference_id"] == hot["reference_id"]
    scores = [c["priority"]["score"] for c in queue]
    assert scores == sorted(scores, reverse=True)
    assert queue[0]["department"]["zone"] == "South"
