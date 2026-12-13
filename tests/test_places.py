# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.places import is_inside_private, place_kind

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("NAMMAVOICE_SEED", "0")


def analyze(text, language="en", existing_draft=None, **extra):
    body = {"transcript": text, "language": language, "existing_draft": existing_draft, **extra}
    return client.post("/api/analyze", json=body).json()


# ---- classification ----

@pytest.mark.parametrize(
    "text",
    ["There is garbage in my office", "water leak inside the house", "sewage at my flat",
     "ऑफिस में कचरा है", "घर के अंदर पानी लीक हो रहा है", "ಆಫೀಸ್‌ನಲ್ಲಿ ಕಸ ಇದೆ", "ಮನೆಯಲ್ಲಿ ನೀರು ಸೋರುತ್ತಿದೆ"],
)
def test_problem_inside_private_premises_is_detected(text):
    assert is_inside_private(text)


@pytest.mark.parametrize(
    "text",
    ["garbage outside my office", "pothole near my house", "garbage in front of my flat",
     "pothole in my street", "garbage in my area near the temple", "घर के पास गड्ढा है"],
)
def test_public_spot_next_to_private_one_is_not_private(text):
    assert not is_inside_private(text)


@pytest.mark.parametrize(
    "text, kind",
    [("my office", "private"), ("my house", "private"), ("home", "private"), ("it is in my flat", "private"),
     ("here", "vague"), ("nearby", "vague"), ("I don't know", "vague"), ("my area", "vague"),
     ("ಇಲ್ಲಿ", "vague"), ("पता नहीं", "vague"), ("मेरा घर", "private"),
     ("Koramangala bus stop", None), ("5th main road", None), ("near the temple", None)],
)
def test_place_kind(text, kind):
    assert place_kind(text) == kind


def test_a_landmark_taken_from_near_my_house_is_only_ever_vague():
    assert place_kind("my house", from_answer=False) == "vague"
    assert place_kind("Indiranagar metro", from_answer=False) is None


# ---- the conversation ----

def test_garbage_in_my_office_asks_whether_it_is_public_or_private():
    d = analyze("There is garbage in my office")
    assert d["category"] == "garbage" and d["privacy_check"] == "pending"
    assert d["missing_fields"][0] == "privacy" and not d["location"]["landmark"]
    assert "public" in d["followup_question"] and "private" in d["followup_question"]


def test_saying_private_ends_the_report_and_it_can_never_be_filed():
    d = analyze("There is garbage in my office")
    d = analyze("it's private", existing_draft=d, answer_for="privacy")
    assert d["privacy_check"] == "private" and not d["is_complete"]
    assert "private property" in d["followup_question"] and "can't" in d["followup_question"]
    assert client.post("/api/complaints/confirm", json={"draft": d}).status_code == 400
    assert client.get("/api/complaints").json() == []


def test_saying_public_carries_on_and_asks_for_the_place():
    d = analyze("There is garbage in my office")
    d = analyze("public, it is on the street", existing_draft=d, answer_for="privacy")
    assert d["privacy_check"] == "public" and d["missing_fields"] == ["location"]
    assert "Where is it" in d["followup_question"]
    d = analyze("5th main road near the temple", existing_draft=d, answer_for="location")
    assert d["is_complete"] and d["location"]["landmark"]
    assert client.post("/api/complaints/confirm", json={"draft": d}).status_code == 200


def test_an_unclear_answer_asks_again_and_does_not_change_the_problem():
    d = analyze("There is garbage in my office")
    d = analyze("hmm I am not sure about the water leak", existing_draft=d, answer_for="privacy")
    assert d["privacy_check"] == "pending" and d["missing_fields"][0] == "privacy"
    assert d["category"] == "garbage"  # the answer is never read as a new problem


def test_my_office_as_the_location_answer_also_asks_public_or_private():
    d = analyze("garbage is piling up")
    d = analyze("my office", existing_draft=d, answer_for="location")
    assert d["privacy_check"] == "pending" and not d["location"]["landmark"]
    d = analyze("public", existing_draft=d, answer_for="privacy")
    d = analyze("my office", existing_draft=d, answer_for="location")  # still not a place
    assert d["location_hint"] == "vague" and d["privacy_check"] == "public"


def test_vague_answers_are_not_filed_as_the_place():
    d = analyze("garbage is piling up")
    d = analyze("here", existing_draft=d, answer_for="location")
    assert d["location_hint"] == "vague" and not d["location"]["landmark"]
    assert "street name or a landmark" in d["followup_question"]


def test_near_my_house_asks_for_the_street_instead_of_saving_my_house():
    d = analyze("garbage dumped near my house")
    assert d["location_hint"] == "vague" and not d["is_complete"]


def test_gps_does_not_skip_the_public_or_private_question():
    # A GPS pin can be inside a building, so "in my office" is still confirmed.
    d = analyze("There is garbage in my office", latitude=12.9352, longitude=77.6245)
    assert d["privacy_check"] == "pending" and not d["is_complete"]
    d = analyze("public", existing_draft=d, answer_for="privacy", latitude=12.9352, longitude=77.6245)
    assert d["is_complete"]


def test_questions_are_translated():
    d = analyze("ಆಫೀಸ್‌ನಲ್ಲಿ ಕಸ ಇದೆ", language="kn")
    assert d["privacy_check"] == "pending" and "ಸಾರ್ವಜನಿಕ" in d["followup_question"]
    d = analyze("ऑफिस में कचरा है", language="hi")
    assert d["privacy_check"] == "pending" and "सार्वजनिक" in d["followup_question"]
    d = analyze("निजी है", language="hi", existing_draft=d, answer_for="privacy")
    assert d["privacy_check"] == "private" and "निजी" in d["followup_question"]


@pytest.mark.parametrize(
    "text, answer",
    [("private", "private"), ("it is inside my office", "private"), ("not public", "private"),
     ("public", "public"), ("on the street outside", "public"), ("not private", "public"),
     ("निजी", "private"), ("सार्वजनिक", "public"), ("ಖಾಸಗಿ", "private"), ("ಸಾರ್ವಜನಿಕ", "public"),
     ("hmm", None), ("public and private", None), ("", None)],
)
def test_classify_privacy_answer(text, answer):
    from nammavoice.places import classify_privacy_answer

    assert classify_privacy_answer(text) == answer


# ---- garbage is now routed to a corporation and ward ----

def test_garbage_is_routed_to_a_corporation_and_ward():
    d = analyze("garbage not collected near Koramangala West")
    assert d["department"]["agency_code"] == "BSWML"
    assert d["department"]["zone"] == "South" and d["department"]["ward_no"] == 29


def test_garbage_in_a_wide_area_asks_the_ward_question():
    d = analyze("garbage not collected near Jayanagar bus stop")
    assert d["missing_fields"] == ["ward"] and d["department"]["zone"] == "South"


def test_water_and_power_are_still_citywide():
    d = analyze("water is leaking near Koramangala West")
    assert d["department"]["zone"] is None and d["is_complete"]
