# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.duplicates import distance_meters, same_place
from nammavoice.followup import LocationData
from nammavoice.storage import get_db_path

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    yield


def analyze(text, landmark=None, language="en", **extra):
    body = {"transcript": text, "language": language, "manual_landmark": landmark, **extra}
    return client.post("/api/analyze", json=body).json()


def file(text, landmark=None, **extra):
    draft = analyze(text, landmark, **extra)
    return client.post("/api/complaints/confirm", json={"draft": draft}).json()


def test_first_report_has_no_duplicates():
    draft = analyze("water leak", "Koramangala bus stop")
    assert draft["similar_count"] == 0
    assert "reported this nearby" not in draft["spoken_summary"]


def test_same_problem_same_landmark_is_counted():
    file("water leak", "Koramangala bus stop")
    file("pipe is leaking", "koramangala bus stop")
    draft = analyze("water leak", "Koramangala bus stop")
    assert draft["similar_count"] == 2
    assert "2 others have reported this nearby" in draft["spoken_summary"]


def test_single_duplicate_uses_singular():
    file("water leak", "Koramangala bus stop")
    draft = analyze("water leak", "Koramangala bus stop")
    assert "1 other person has reported this nearby" in draft["spoken_summary"]


def test_different_category_or_place_is_not_counted():
    file("water leak", "Koramangala bus stop")
    assert analyze("big pothole", "Koramangala bus stop")["similar_count"] == 0
    assert analyze("water leak", "Indiranagar metro")["similar_count"] == 0


def test_resolved_complaints_are_not_counted():
    ref = file("water leak", "Koramangala bus stop")["reference_id"]
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("UPDATE complaints SET status = 'RESOLVED' WHERE reference_id = ?", (ref,))
    assert analyze("water leak", "Koramangala bus stop")["similar_count"] == 0


def test_seeded_samples_are_never_counted():
    # The Koramangala park garbage sample must not inflate a real user's count.
    assert analyze("garbage dump", "Koramangala park")["similar_count"] == 0


def test_gps_within_150m_matches_and_far_does_not():
    file("water leak", None, latitude=12.9352, longitude=77.6245)
    near = analyze("water leak", None, latitude=12.9358, longitude=77.6248)
    far = analyze("water leak", None, latitude=12.9500, longitude=77.6245)
    assert near["similar_count"] == 1 and far["similar_count"] == 0


def test_short_or_missing_landmarks_do_not_match():
    a, b = LocationData(landmark="MG"), LocationData(landmark="MG")
    assert not same_place(a, b)
    assert not same_place(LocationData(), LocationData())


def test_distance_helper():
    assert distance_meters(12.0, 77.0, 12.0, 77.0) == 0
    assert 100 < distance_meters(12.9352, 77.6245, 12.9362, 77.6245) < 120


@pytest.mark.parametrize("lang,word", [("kn", "ಹತ್ತಿರದಲ್ಲಿ"), ("hi", "पास में")])
def test_summary_is_translated(lang, word):
    file("water leak", "Koramangala bus stop")
    draft = analyze("water leak", "Koramangala bus stop", language=lang)
    assert word in draft["spoken_summary"]
