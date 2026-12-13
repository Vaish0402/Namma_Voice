# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.departments import lookup_department
from nammavoice.priority import compute_priority
from nammavoice.zones import ZONES, _boundaries, _load, resolve_zone, ward_from_coords, zone_from_coords, zone_from_text

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("NAMMAVOICE_SEED", "0")


def analyze(text, landmark=None, existing_draft=None, **extra):
    body = {
        "transcript": text,
        "language": "en",
        "manual_landmark": landmark,
        "existing_draft": existing_draft,
        **extra,
    }
    return client.post("/api/analyze", json=body).json()


# ---- zones ----

def test_csv_loads_all_369_wards():
    from nammavoice.zones import _index

    wards = [p for p in _index().values() if p.level == 0]
    assert len(wards) == 369
    assert {c for p in wards for c in p.corporations} == set(ZONES)


def test_known_locality_resolves():
    assert zone_from_text("near Jayanagar bus stop").code == "south"
    # The data file puts Indiranagar under Central (C.V. Raman Nagar zone).
    assert zone_from_text("Indiranagar metro").code == "central"


def test_ward_name_gives_ward_and_beats_division():
    z = zone_from_text("bus stand at Shivajinagar")
    assert (z.code, z.ward_no, z.ward_name) == ("central", 5, "Shivajinagar")
    z = zone_from_text("Koramangala East")
    assert (z.code, z.ward_no) == ("south", 28)


def test_division_match_has_no_ward_and_spelling_variants_match():
    z = zone_from_text("Jayanagar 4th block")
    assert z.code == "south" and z.ward_no is None
    assert zone_from_text("Hoysala Nagar Central").ward_no == 9  # Nagar / Nagara


def test_unknown_place_and_gps_fallback():
    assert zone_from_text("MG Road") is None
    z = resolve_zone("some unknown lane", None, 13.0358, 77.5970)
    assert z.code == "north" and z.ward_no == 56  # GPS inside a ward polygon gives the ward


def test_name_match_is_whole_word():
    assert zone_from_text("hebbalx road") is None
    assert zone_from_text("near Hebbal flyover").code == "north"


def test_gps_picks_nearest_and_rejects_far_points():
    assert zone_from_coords(13.06, 77.59).code == "north"
    assert zone_from_coords(28.61, 77.20) is None  # Delhi
    assert zone_from_coords(999, 999) is None


def test_gps_ward_beats_name_and_none_without_location():
    # A GPS fix is more precise than a place name: Hebbal's GPS wins over the name "Jayanagar".
    z = resolve_zone("Jayanagar", None, 13.0358, 77.5970)
    assert (z.code, z.ward_no, z.ward_name) == ("north", 56, "Hebbal")
    assert resolve_zone("Jayanagar", None, None, None).code == "south"  # no GPS: name is used
    assert resolve_zone(None, None, None, None) is None


# ---- ward boundaries (GPS) ----

def test_boundaries_cover_every_csv_ward_exactly():
    keys = {(w["c"], w["n"]) for w in _boundaries()}
    assert len(keys) == 369 and keys == set(_load()[1])


def test_gps_inside_known_wards():
    z = ward_from_coords(12.9352, 77.6245)  # Koramangala
    assert (z.code, z.ward_no, z.ward_name) == ("south", 28, "Koramangala East")
    z = ward_from_coords(12.9784, 77.6408)  # Indiranagar
    assert z.code == "central"
    assert ward_from_coords(13.0358, 77.5970).ward_name == "Hebbal"


def test_gps_outside_every_ward_is_none_and_resolve_falls_back():
    assert ward_from_coords(28.61, 77.20) is None  # Delhi
    # Just outside the city's ward polygons (12.80, 77.40) but within reach of a corporation
    # centre: the coarse fallback gives the corporation only, never a ward.
    assert ward_from_coords(12.80, 77.40) is None
    z = resolve_zone(None, None, 12.80, 77.40)
    assert z.code == "south" and z.ward_no is None


def test_invalid_gps_is_ignored():
    assert resolve_zone(None, None, 999, 999) is None
    assert resolve_zone("Jayanagar", None, 999, 999).code == "south"  # falls back to the name


def test_only_city_corporation_work_is_zoned():
    z = ZONES["south"]
    assert lookup_department("pothole", z).zone == "South"
    assert "South" in lookup_department("pothole", z).agency_name
    assert lookup_department("water_leak", z).zone is None  # BWSSB is citywide
    assert lookup_department("pothole").zone is None


def test_analyze_routes_to_zone_and_ward():
    d = analyze("pothole on my road", "Koramangala East")
    assert d["department"]["ward_no"] == 28
    assert d["department"]["ward_name"] == "Koramangala East"
    d = analyze("pothole on my road", "Koramangala West")
    assert d["department"]["zone"] == "South" and d["is_complete"]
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
    d = analyze("urgent dangerous pothole near the school", "Hebbal school")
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


# ---- ward follow-up ----

def test_wide_area_asks_for_the_ward_once_and_lists_few_options():
    d = analyze("pothole on my road", "Jayanagar 4th block")
    assert d["missing_fields"] == ["ward"] and not d["is_complete"]
    assert d["ward_options"] and all(o in d["followup_question"] for o in d["ward_options"])
    assert d["department"]["zone"] == "South" and d["department"]["ward_no"] is None


def test_answering_with_a_ward_name_pins_the_ward():
    d = analyze("pothole on my road", "Jayanagar 4th block")
    pick = d["ward_options"][0]
    d2 = analyze(pick, existing_draft=d, answer_for="ward")
    assert d2["is_complete"] and d2["ward_asked"]
    assert d2["department"]["ward_name"] == pick
    assert d2["spoken_summary"]


def test_unhelpful_ward_answer_still_completes_with_corporation_only():
    d = analyze("pothole on my road", "Jayanagar 4th block")
    d2 = analyze("I do not know", existing_draft=d, answer_for="ward")
    assert d2["is_complete"] and d2["department"]["zone"] == "South"
    assert d2["department"]["ward_no"] is None
    assert d2["category"] == "pothole"  # the answer never changes the problem type


def test_ward_not_asked_when_gps_ward_known_or_ward_named_or_not_council_work():
    assert analyze("pothole", "Jayanagar 4th block", latitude=12.9352, longitude=77.6245)["is_complete"]
    assert analyze("pothole", "Koramangala West")["is_complete"]  # a ward name
    assert analyze("water is leaking", "Jayanagar 4th block")["is_complete"]  # BWSSB, citywide
    assert analyze("pothole", "bus stop")["is_complete"]  # no known place


def test_filing_never_requires_the_ward_answer():
    d = analyze("pothole on my road", "Jayanagar 4th block")
    c = client.post("/api/complaints/confirm", json={"draft": d})
    assert c.status_code == 200 and c.json()["department"]["zone"] == "South"


def test_correcting_location_can_ask_again_for_a_new_place():
    d = analyze("pothole on my road", "Jayanagar 4th block")
    d = analyze("x", existing_draft=d, answer_for="ward")
    d = analyze("Rajajinagar", existing_draft=d, correcting="location", answer_for="location")
    assert d["missing_fields"] == ["ward"]
    assert len(d["ward_options"]) > 4 and "Rajajinagar" not in d["followup_question"]  # generic
